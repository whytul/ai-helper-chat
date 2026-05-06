# ai-helper-ai

LLM 게이트웨이 (FastAPI). 프로젝트 전반 문서는 [루트 README](../README.md), 보안 항목은 [SECURITY_TODO.md](../SECURITY_TODO.md) 참고.

## 실행

```bash
uv sync
uv run uvicorn ai_helper_ai.main:app --port 8000
```

## 가드

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
```

또는 루트에서 `make check-ai-service`.
