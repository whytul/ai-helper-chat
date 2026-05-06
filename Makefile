# 단일 진입점 가드 명령
# 망분리 환경에서도 동일하게 동작 — `make check` 만 통과하면 머지 가능 상태로 간주.
# CI 러너(GitHub Actions / Jenkins / GitLab)는 이 타깃을 호출하기만 하면 됨.

.PHONY: check check-backend check-ai-service check-secrets fmt fmt-backend fmt-ai-service

check: check-backend check-ai-service check-secrets

check-backend:
	cd backend && ./gradlew check

check-ai-service:
	cd ai-service && uv run ruff check .
	cd ai-service && uv run ruff format --check .
	cd ai-service && uv run pytest -q

check-secrets:
	gitleaks detect --no-banner --redact

fmt: fmt-backend fmt-ai-service

fmt-backend:
	cd backend && ./gradlew spotlessApply

fmt-ai-service:
	cd ai-service && uv run ruff format .
	cd ai-service && uv run ruff check --fix .
