"""Local embedding model wrapper (ARCHITECTURE.md D83).

`sentence-transformers`, not a hosted embeddings API — no new API key, works
offline, consistent with the existing Groq-only/no-OpenAI-or-Anthropic-direct
stance. Loaded lazily and cached: importing this module must not pull model
weights off disk, since most call sites (anything for `subtraction_borrowing`
/`decimals`/`boxes_sketches`, or any process that never hits the dialogue
path at all) never need it.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from studyhelp.config import get_settings

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer


@lru_cache
def _model() -> SentenceTransformer:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(get_settings().rag_embedding_model)


def embed(texts: list[str]) -> NDArray[np.float32]:
    """L2-normalized embeddings, one row per input text — normalized up
    front so retrieval's cosine similarity is a plain dot product
    (`index.py`), not a per-query renormalization."""
    if not texts:
        return np.empty((0, 0), dtype=np.float32)
    vectors = _model().encode(texts, normalize_embeddings=True, convert_to_numpy=True)
    return np.asarray(vectors, dtype=np.float32)


def embed_one(text: str) -> NDArray[np.float32]:
    return np.asarray(embed([text])[0], dtype=np.float32)
