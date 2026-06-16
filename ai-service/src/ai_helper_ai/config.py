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
    # 갈래2(전문읽기)는 롱컨텍스트가 전제 — gemma4:e4b(작은 컨텍스트) 대신 num_ctx 32K 를
    # 박은 커스텀 모델(ollama/Modelfile.gemma4-12b-long)을 기본으로. OpenAI 경로(/v1)는
    # 요청에서 num_ctx 를 못 받으므로 모델 자체에 박아 silent truncation(거짓 정확성)을 차단한다.
    llm_model: str = Field(default="gemma4-12b-long")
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

    # ===== 갈래2(전문읽기) MVP — G1 =====
    # 원본 문서 루트. ai-service 작업 디렉토리 기준 상대 경로(절대 경로도 허용).
    # doc_id = 이 디렉토리 기준 상대 경로(POSIX) — 후일 Postgres 스키마 키로 그대로 승격 가능.
    fulltext_docs_dir: str = Field(default="data/docs")
    # 모델의 num_ctx 와 일치시킬 것(Modelfile.gemma4-12b-long = 32768). 전문이 이 한도에
    # 들어가는지 판정하는 기준. 모델 교체 시 함께 조정.
    fulltext_num_ctx: int = Field(default=32768)
    # system 프롬프트 + 질문 + 응답 생성분 여유. 전문 토큰 + 이 reserve 가 num_ctx 를
    # 넘으면 답하지 않고 명시 거부(거짓 정확성 차단). bge-m3 토크나이저(≠Gemma)의 오차도
    # 이 보수적 마진으로 흡수.
    fulltext_reserve_tokens: int = Field(default=4096)


settings = Settings()
