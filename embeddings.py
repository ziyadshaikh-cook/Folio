"""Offline MiniLM encoding and exact cosine search over the original paragraphs."""

import os
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache

from retrieval import ROOT, TOP_K, Paragraph, words

REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MODEL_DIR = ROOT / ".models" / "all-MiniLM-L6-v2" / REVISION
BATCH_SIZE = 16
MAX_TOKENS = 256
DIMENSIONS = 384


class EmbeddingError(RuntimeError):
    """An optional local dependency or model could not be used."""


@dataclass(frozen=True)
class EmbeddingHit:
    paragraph: Paragraph
    score: float


class MiniLM:
    def __init__(self):
        if not (MODEL_DIR / "model.safetensors").is_file():
            raise EmbeddingError("The local MiniLM weights are missing.")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        try:
            import torch
            from tokenizers import Tokenizer
            from transformers import AutoModel

            torch.set_num_threads(min(4, torch.get_num_threads()))
            self.tokenizer = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
            self.tokenizer.enable_truncation(max_length=MAX_TOKENS)
            self.tokenizer.enable_padding()
            self.model = AutoModel.from_pretrained(
                str(MODEL_DIR),
                local_files_only=True,
                trust_remote_code=False,
                use_safetensors=True,
            )
            self.model.cpu().eval()
        except Exception as exc:
            # Optional native libraries and tokenizer files raise different errors.
            raise EmbeddingError("Cannot load the local CPU encoder.") from exc

    def encode(self, texts: list[str]):
        """Average non-padding tokens, then give each row unit length."""
        import numpy as np
        import torch

        vectors = np.empty((len(texts), DIMENSIONS), dtype=np.float32)
        truncated = 0
        with torch.inference_mode():
            for start in range(0, len(texts), BATCH_SIZE):
                batch = self.tokenizer.encode_batch(texts[start : start + BATCH_SIZE])
                truncated += sum(bool(item.overflowing) for item in batch)
                ids = torch.tensor([item.ids for item in batch], device="cpu")
                mask = torch.tensor(
                    [item.attention_mask for item in batch], device="cpu"
                )
                hidden = self.model(
                    input_ids=ids, attention_mask=mask
                ).last_hidden_state
                valid = mask.unsqueeze(-1)
                pooled = (hidden * valid).sum(dim=1) / valid.sum(dim=1).clamp_min(1)
                vectors[start : start + len(batch)] = torch.nn.functional.normalize(
                    pooled, dim=1
                ).numpy()
        return vectors, truncated


@lru_cache(maxsize=1)
def load_encoder() -> MiniLM:
    """Share model weights only. Text and vectors belong to the caller."""
    return MiniLM()


class EmbeddingIndex:
    def __init__(self, paragraphs: Iterable[Paragraph]):
        self.paragraphs = sorted(paragraphs, key=lambda p: p.id)
        self.truncated = 0
        self.vector_bytes = 0
        if self.paragraphs:
            self.encoder = load_encoder()
            texts = [f"{p.heading}\n{p.text}".strip() for p in self.paragraphs]
            self.vectors, self.truncated = self.encoder.encode(texts)
            self.vector_bytes = self.vectors.nbytes

    def search(self, query: str, *, filename: str | None = None) -> list[EmbeddingHit]:
        if not self.paragraphs or not words(query):
            return []
        import numpy as np

        query_vectors, _ = self.encoder.encode([query])
        scores = self.vectors @ query_vectors[0]
        if filename is not None:
            for i, p in enumerate(self.paragraphs):
                if p.filename != filename:
                    scores[i] = -np.inf
        # Stable ordering preserves ascending paragraph IDs for equal scores.
        ranked = np.argsort(-scores, kind="stable")[:TOP_K]
        return [
            EmbeddingHit(self.paragraphs[i], float(scores[i]))
            for i in ranked
            if scores[i] > 0
        ]
