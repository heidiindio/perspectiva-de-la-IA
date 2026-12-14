"""Embeddings: OpenAI en produccion. 'hash' solo para pruebas sin internet."""
import hashlib
import math
import os
import re
from typing import List, Optional, Tuple

from agno.knowledge.embedder.base import Embedder
from agno.knowledge.embedder.openai import OpenAIEmbedder


class HashEmbedder(Embedder):  # dimensions = 1536 (heredado)
    """Embedder determinista (bolsa de palabras hasheada) usado solo en tests offline."""

    def _vec(self, text: str) -> List[float]:
        v = [0.0] * self.dimensions
        for tok in re.findall(r"\w+", text.lower()):
            h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
            v[h % self.dimensions] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def get_embedding(self, text: str) -> List[float]:
        return self._vec(text)

    def get_embedding_and_usage(self, text: str) -> Tuple[List[float], Optional[dict]]:
        return self._vec(text), None

    async def async_get_embedding(self, text: str) -> List[float]:
        return self._vec(text)

    async def async_get_embedding_and_usage(self, text: str) -> Tuple[List[float], Optional[dict]]:
        return self._vec(text), None


def get_embedder() -> Embedder:
    if os.getenv("EMBEDDER", "openai") == "hash":
        return HashEmbedder()
    return OpenAIEmbedder(id="text-embedding-3-small", dimensions=1536)
