"""Rescore the first 20 Combined passages with an offline CPU cross-encoder."""

from dataclasses import dataclass
from functools import lru_cache
from math import isfinite

from combined import CombinedIndex
from embeddings import configure_local_cpu, passage_text
from profiling import event, stage
from retrieval import ROOT, TOP_K, Paragraph

REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
MODEL_DIR = ROOT / ".models" / "ms-marco-MiniLM-L6-v2" / REVISION
SHORTLIST = 20
BATCH_SIZE = 8
MAX_TOKENS = 512


class RerankError(RuntimeError):
    """The optional reranker could not score this query locally."""


class CrossEncoder:
    def __init__(self):
        if not (MODEL_DIR / "model.safetensors").is_file():
            raise RerankError("Missing local cross-encoder weights.")
        try:
            configure_local_cpu()
            from tokenizers import Tokenizer
            from transformers import AutoModelForSequenceClassification

            self.tokenizer = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
            self.tokenizer.enable_truncation(max_length=MAX_TOKENS)
            self.tokenizer.enable_padding()
            self.model = (
                AutoModelForSequenceClassification.from_pretrained(
                    str(MODEL_DIR),
                    local_files_only=True,
                    trust_remote_code=False,
                    use_safetensors=True,
                )
                .cpu()
                .eval()
            )
        except Exception as exc:
            raise RerankError("Cannot load the local cross-encoder.") from exc

    def score(self, query: str, texts: list[str]) -> list[float]:
        """Encode pairs together. The second segment contains the passage."""
        import torch

        scores = []
        with torch.inference_mode():
            for start in range(0, len(texts), BATCH_SIZE):
                pairs = [(query, t) for t in texts[start : start + BATCH_SIZE]]
                batch = self.tokenizer.encode_batch(pairs)
                output = self.model(
                    input_ids=torch.tensor([p.ids for p in batch], device="cpu"),
                    attention_mask=torch.tensor(
                        [p.attention_mask for p in batch], device="cpu"
                    ),
                    token_type_ids=torch.tensor(
                        [p.type_ids for p in batch], device="cpu"
                    ),
                )
                scores.extend(output.logits[:, 0].tolist())
        return scores


@lru_cache(maxsize=1)
def load_reranker() -> CrossEncoder:
    with stage("reranker_load"):
        model = CrossEncoder()
        event("reranker_load")
        return model


@dataclass(frozen=True)
class RerankedHit:
    paragraph: Paragraph
    score: float
    combined_rank: int


@dataclass
class RerankedIndex:
    combined: CombinedIndex

    def search(
        self, query: str, *, filename: str | None = None, limit: int = TOP_K
    ) -> list[RerankedHit]:
        if limit <= 0:
            return []
        candidates = self.combined.search(query, filename=filename, limit=SHORTLIST)
        if not candidates:
            return []
        texts = [passage_text(h.paragraph) for h in candidates]
        try:
            model = load_reranker()
            with stage("reranking"):
                scores = model.score(query, texts)
        except (OSError, RuntimeError, MemoryError, ValueError) as exc:
            raise RerankError("Cannot score this shortlist locally.") from exc
        if len(scores) != len(candidates) or not all(map(isfinite, scores)):
            raise RerankError("Invalid cross-encoder scores.")
        hits = [
            RerankedHit(h.paragraph, score, rank)
            for rank, (h, score) in enumerate(zip(candidates, scores, strict=True), 1)
        ]
        # Stable sorting preserves the Combined order on equal raw logits.
        return sorted(hits, key=lambda h: -h.score)[:limit]
