"""Turn text into vectors (lists of numbers) so that similar text can be found."""
import logging
import threading
from functools import lru_cache

from sklearn.feature_extraction.text import HashingVectorizer

from . import config

log = logging.getLogger(__name__)


_lock = threading.Lock()


def _model():
    with _lock:      # load the model once, even if two steps ask at the same time
        return _load_model()


@lru_cache(maxsize=1)
def _load_model():
    """Load a small meaning-based model. Returns None if it is not available."""
    if config.EMBEDDINGS == "hash":
        return None
    try:
        from fastembed import TextEmbedding
        return TextEmbedding("BAAI/bge-small-en-v1.5")
    except Exception as exc:
        log.warning("Embedding model not available (%s). Using simple hashing.", type(exc).__name__)
        return None


def semantic() -> bool:
    return _model() is not None


def embed(texts: list[str]) -> list[list[float]]:
    model = _model()
    if model:
        return [v.tolist() for v in model.embed(texts)]
    hasher = HashingVectorizer(analyzer="char_wb", ngram_range=(3, 5), n_features=512, norm="l2")
    return hasher.transform(texts).toarray().tolist()


def similarity(a: str, b: str) -> float:
    va, vb = embed([a, b])
    return sum(x * y for x, y in zip(va, vb))
