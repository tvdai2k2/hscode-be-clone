"""
app/retrieval/embedding/bge_m3_client.py
Client sinh vector embedding đa ngôn ngữ bằng BGE-M3, self-host.
Dùng chung cho việc vector hóa mô tả hàng hóa và dữ liệu HS Code khi index.
"""
from functools import lru_cache

from app.config import get_settings

settings = get_settings()


@lru_cache
def _load_model():
    """Load model BGE-M3 một lần duy nhất (singleton) để tránh tốn RAM/khởi động lại."""
    import torch
    from FlagEmbedding import BGEM3FlagModel

    # fp16 chỉ nhanh trên GPU; trên CPU torch hỗ trợ half-precision rất kém
    # nên phải chạy fp32, nếu không bước embed sẽ chậm bất thường.
    return BGEM3FlagModel(settings.EMBEDDING_MODEL_NAME, use_fp16=torch.cuda.is_available())


class BGEM3EmbeddingClient:
    """Wrapper sinh dense vector từ text bằng BGE-M3 (self-host, in-process)."""

    def __init__(self) -> None:
        self.model = _load_model()

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Trả về danh sách dense vector (1024-dim) tương ứng cho từng text đầu vào."""
        output = self.model.encode(texts, batch_size=12, max_length=512)
        return output["dense_vecs"].tolist()

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]
