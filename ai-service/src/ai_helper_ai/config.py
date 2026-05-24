from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class CollectionSpec:
    """Qdrant 컬렉션 spec — startup ensure 시 사용.

    spec drift 검출 기준이 되므로 한 번 정한 값을 함부로 바꾸지 말 것 (변경 시 재인덱싱 필요).
    """

    def __init__(self, name: str, dense_dim: int, sparse: bool, distance: str) -> None:
        self.name = name
        self.dense_dim = dense_dim
        self.sparse = sparse
        self.distance = distance  # "Cosine" / "Dot" / "Euclid" — Qdrant Distance enum 명에 맞춤.


# chatbot fork (W_chatbot_fork_design § 6) — 문서 corpus 컬렉션.
# bge-m3 spec 답습 (dense_dim=1024 + sparse). startup ensure 시 자동 생성.
COLLECTIONS: list[CollectionSpec] = [
    CollectionSpec(name="docs", dense_dim=1024, sparse=True, distance="Cosine"),
]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_base_url: str = Field(default="http://localhost:11434/v1")
    llm_model: str = Field(default="gemma4:e4b")
    llm_api_key: str = Field(default="ollama")
    # W17 fix (D97) — Phase 7 milestone 측정에서 60s 부족 발견 (LLM call 응답 시간 25~30s,
    # multi-call endpoint 누적 ↑). default 120, env LLM_TIMEOUT_S 로 운영 조정. service
    # hardcoded _LLM_TIMEOUT_S 제거, 모두 이 값 참조.
    llm_timeout_s: float = Field(default=120.0)

    app_host: str = Field(default="0.0.0.0")
    app_port: int = Field(default=8000)

    # Qdrant — dev/CI 는 docker-compose, 운영은 single-binary tar.gz + systemd (W17).
    qdrant_host: str = Field(default="localhost")
    qdrant_port: int = Field(default=6333)  # REST.
    qdrant_grpc_port: int = Field(default=6334)
    qdrant_use_grpc: bool = Field(default=True)  # gRPC 가 upsert/search 둘 다 빠름.
    qdrant_api_key: str | None = Field(default=None)  # 운영 시 token. dev 는 unset.
    # startup 시 COLLECTIONS spec 으로 ensure_collections 호출. 테스트에선 false 로.
    qdrant_auto_ensure: bool = Field(default=True)


settings = Settings()
