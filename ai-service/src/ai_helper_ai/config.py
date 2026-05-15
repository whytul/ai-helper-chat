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


# W6-1B: 단일 통합 컬렉션 placeholder. 분석 모듈(JavaSourceAnalysis/Controller/MyBatis/JPA)
# 청크 매핑은 W6-1C 에서. 통합 컬렉션이라도 payload filter + deterministic uuid5 로
# 부분 재인덱싱(파일 1개 / type 1개) 가능 (메모리 D4/D5 결정).
COLLECTIONS: list[CollectionSpec] = [
    CollectionSpec(name="code_chunks", dense_dim=1024, sparse=True, distance="Cosine"),
    # W6-1D 평가 전용 컬렉션. 운영 corpus 와 물리적 격리 — 검색 노이즈 방지.
    # spec 은 운영과 동일(공정한 baseline). reranker A/B(W6-2)에서도 같은 컬렉션 재사용.
    CollectionSpec(name="eval_corpus", dense_dim=1024, sparse=True, distance="Cosine"),
    # W7 (b2) agentic 시나리오 평가 전용 컬렉션. eval_corpus 와 분리(검색 노이즈 방지).
    # 청크는 ai-service /api/index 직접 호출로 박힘(backend RagPublisher 의 code_chunks
    # hardcoded 우회). 자연 키는 backend 와 일치 — agent 의 search → call_chain chaining 정합.
    CollectionSpec(name="w7_corpus", dense_dim=1024, sparse=True, distance="Cosine"),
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

    # Backend (Java/Spring) — W7 agent 의 get_call_chain tool 이 호출. dev=localhost:8080,
    # 운영=사내 hostname. 미가용 시 tool_error stopped_reason 으로 graceful fail (D20).
    backend_base_url: str = Field(default="http://localhost:8080")
    backend_timeout_s: float = Field(default=10.0)

    # Qdrant — dev/CI 는 docker-compose, 운영은 single-binary tar.gz + systemd (W17).
    qdrant_host: str = Field(default="localhost")
    qdrant_port: int = Field(default=6333)  # REST.
    qdrant_grpc_port: int = Field(default=6334)
    qdrant_use_grpc: bool = Field(default=True)  # gRPC 가 upsert/search 둘 다 빠름.
    qdrant_api_key: str | None = Field(default=None)  # 운영 시 token. dev 는 unset.
    # startup 시 COLLECTIONS spec 으로 ensure_collections 호출. 테스트에선 false 로.
    qdrant_auto_ensure: bool = Field(default=True)


settings = Settings()
