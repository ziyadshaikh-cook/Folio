"""Offline MiniLM encoding and exact cosine search over the original paragraphs."""

import hashlib
import os
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from itertools import groupby
from pathlib import Path

from profiling import event, stage, timed
from retrieval import ROOT, TOP_K, Paragraph, words

REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MODEL_DIR = ROOT / ".models" / "all-MiniLM-L6-v2" / REVISION
CACHE_DIR = ROOT / ".folio-cache"
BATCH_SIZE = 16
MAX_TOKENS = 256
DIMENSIONS = 384


class EmbeddingError(RuntimeError):
    """An optional local dependency or model could not be used."""


@dataclass(frozen=True)
class EmbeddingHit:
    paragraph: Paragraph
    score: float


def configure_local_cpu() -> None:
    """Set up optional inference only when a local model is requested."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    import torch

    torch.set_num_threads(min(4, torch.get_num_threads()))


class MiniLM:
    def __init__(self):
        if not (MODEL_DIR / "model.safetensors").is_file():
            raise EmbeddingError("The local MiniLM weights are missing.")
        try:
            configure_local_cpu()
            from tokenizers import Tokenizer
            from transformers import AutoModel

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


@lru_cache(maxsize=3)
def _asset_digest(path: Path, stamp: tuple[int, ...]) -> bytes:
    """Only reread large weights when their file metadata changes."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").digest()


def model_key() -> bytes:
    """Version the input format, pooling settings and actual local model files."""
    key = hashlib.sha256(f"mean-v1:{REVISION}:{DIMENSIONS}:{MAX_TOKENS}".encode())
    try:
        for name in ("config.json", "tokenizer.json", "model.safetensors"):
            path = MODEL_DIR / name
            stat = path.stat()
            key.update(
                _asset_digest(path, (stat.st_ino, stat.st_size, stat.st_mtime_ns))
            )
    except OSError as exc:
        raise EmbeddingError("Cannot read local MiniLM files.") from exc
    return key.digest()


@lru_cache(maxsize=1)
def _encoder_for(key: bytes) -> MiniLM:
    with stage("encoder_load"):
        model = MiniLM()
        event("encoder_load")
        return model


def load_encoder() -> MiniLM:
    return _encoder_for(model_key())


@timed("embedding_cache_read")
def _read_vectors(path: Path, key: bytes, count: int):
    """Read a bounded numeric payload. Never deserialize Python objects."""
    import numpy as np

    size = 32 + 4 + count * DIMENSIONS * 4
    with path.open("rb") as stream:
        data = stream.read(size + 1)
    if len(data) != size or data[:32] != hashlib.sha256(key + data[32:]).digest():
        return None
    truncated = int.from_bytes(data[32:36], "little")
    vectors = np.frombuffer(data, dtype="<f4", offset=36).reshape(count, DIMENSIONS)
    if truncated > count or not np.isfinite(vectors).all():
        return None
    return vectors, truncated


def _save_vectors(path: Path, key: bytes, vectors, truncated: int) -> None:
    """Publish a complete file atomically, even with multiple local sessions."""
    payload = (
        truncated.to_bytes(4, "little") + vectors.astype("<f4", copy=False).tobytes()
    )
    with tempfile.NamedTemporaryFile(dir=path.parent, delete_on_close=False) as tmp:
        tmp.write(hashlib.sha256(key + payload).digest())
        tmp.write(payload)
        tmp.close()
        os.replace(tmp.name, path)


def passage_text(p: Paragraph) -> str:
    return f"{p.heading}\n{p.text}".strip()


class EmbeddingIndex:
    @timed("embedding_index")
    def __init__(
        self, paragraphs: Iterable[Paragraph], *, cache_scope: str | None = None
    ):
        self.paragraphs = sorted(paragraphs, key=lambda p: p.id)
        self.truncated = 0
        self.vector_bytes = 0
        self.reused_files = 0
        self.cache_error = False
        if not self.paragraphs:
            return
        self.encoder = load_encoder()
        texts = [passage_text(p) for p in self.paragraphs]
        if cache_scope is None:
            # Keep independent evaluation builds independent of the app cache.
            self.vectors, self.truncated = self._encode_documents(texts)
        else:
            import numpy as np

            self.model_key = model_key()
            self.vectors = np.empty((len(texts), DIMENSIONS), dtype=np.float32)
            start = 0
            for name, group in groupby(self.paragraphs, key=lambda p: p.filename):
                end = start + sum(1 for _ in group)
                vectors, truncated = self._file_vectors(
                    cache_scope, name, texts[start:end]
                )
                self.vectors[start:end] = vectors
                self.truncated += truncated
                start = end
        self.vector_bytes = self.vectors.nbytes

    @timed("embedding_generation")
    def _encode_documents(self, texts):
        return self.encoder.encode(texts)

    def _file_vectors(self, scope: str, name: str, texts: list[str]):
        # Bind each row to the exact ordered MiniLM inputs, including headings.
        digest = hashlib.sha256(self.model_key)
        for text in texts:
            digest.update(hashlib.sha256(text.encode()).digest())
        key = digest.digest()
        slot = hashlib.sha256(f"{scope}/{name}".encode()).hexdigest()
        path = CACHE_DIR / f"{slot}.vec"
        try:
            if CACHE_DIR.is_symlink() or CACHE_DIR.is_junction() or path.is_symlink():
                raise OSError("Linked cache")
            CACHE_DIR.mkdir(mode=0o700, exist_ok=True)
            if path.exists():
                saved = _read_vectors(path, key, len(texts))
                if saved is not None:
                    self.reused_files += 1
                    event("cache_hit")
                    return saved
        except OSError:
            self.cache_error = True
            event("cache_miss")
            return self._encode_documents(texts)

        event("cache_miss")
        vectors, truncated = self._encode_documents(texts)
        try:
            _save_vectors(path, key, vectors, truncated)
        except OSError:
            self.cache_error = True
        return vectors, truncated

    def search(
        self, query: str, *, filename: str | None = None, limit: int = TOP_K
    ) -> list[EmbeddingHit]:
        if not self.paragraphs or not words(query) or limit <= 0:
            return []
        with stage("query_embedding"):
            query_vectors, _ = self.encoder.encode([query])
        return self._rank_vectors(query_vectors, filename, limit)

    @timed("vector")
    def _rank_vectors(self, query_vectors, filename, limit):
        import numpy as np

        scores = self.vectors @ query_vectors[0]
        if filename is not None:
            for i, p in enumerate(self.paragraphs):
                if p.filename != filename:
                    scores[i] = -np.inf
        # Stable ordering preserves ascending paragraph IDs for equal scores.
        ranked = np.argsort(-scores, kind="stable")[:limit]
        return [
            EmbeddingHit(self.paragraphs[i], float(scores[i]))
            for i in ranked
            if scores[i] > 0
        ]
