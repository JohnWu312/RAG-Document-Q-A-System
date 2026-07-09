"""本地可重复 embedding 实现, 主要用于测试和无外部依赖场景."""

import hashlib
import re


class HashEmbeddings:
    """把 token 哈希到固定维度向量, 结果可重复但不追求语义质量."""
    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def _embed(self, text: str) -> list[float]:
        """把文本压成固定长度向量, 方便做轻量实验或测试."""
        vector = [0.0] * 32
        for token in re.findall(r"\w+", text.lower()):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            vector[digest[0] % len(vector)] += 1.0
        return vector
