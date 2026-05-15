"""Phase 7 milestone — pytest fixture (corpus loader, latency tracker).

pytest -m phase7_milestone -v 로 마일스톤 측정 실행. 6 PR 머지 후 실 backend +
실 LLM + 실 Qdrant 가동 가정.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

_CORPUS_BASE = Path(__file__).parent.parent  # tests/eval/

W7_DIR = _CORPUS_BASE / "w7_corpus"
W9_DIR = _CORPUS_BASE / "w9_corpus"
PETCLINIC_DIR = _CORPUS_BASE / "phase7_corpus" / "petclinic"


def _load_java_sources(corpus_dir: Path) -> list[str]:
    """corpus 디렉토리의 모든 .java 파일 → source string list."""
    if not corpus_dir.exists():
        return []
    return [p.read_text() for p in sorted(corpus_dir.glob("*.java"))]


@pytest.fixture(scope="session")
def w7_w9_sources() -> list[str]:
    """통제 corpus — w7+w9 합쳐 multi-file resolve 가능."""
    return _load_java_sources(W7_DIR) + _load_java_sources(W9_DIR)


@pytest.fixture(scope="session")
def petclinic_sources() -> list[str]:
    """OSS PetClinic corpus (Apache 2.0). 25 Java files."""
    return _load_java_sources(PETCLINIC_DIR)


@pytest.fixture(scope="session")
def backend_available() -> bool:
    """backend (Spring Boot) 가용 — env BACKEND_AVAILABLE=1 또는 health check.

    측정 실행 시 6 PR 머지 + backend 가동 필수. 미가동 시 skip.
    """
    return os.environ.get("BACKEND_AVAILABLE", "").lower() in {"1", "true", "yes"}


@pytest.fixture(scope="session")
def llm_available() -> bool:
    """LLM (Ollama gemma4:e4b) 가용 — env LLM_AVAILABLE=1.

    실 LLM 호출 측정 시 활성. 미활성 시 monkey-patch 또는 skip.
    """
    return os.environ.get("LLM_AVAILABLE", "").lower() in {"1", "true", "yes"}


@pytest.fixture(scope="session")
def qdrant_available() -> bool:
    """Qdrant 가용 — env QDRANT_AVAILABLE=1 또는 6333 health check.

    RAG endpoint (W6/D9/W7/W11/W15) 측정 시 필수.
    """
    return os.environ.get("QDRANT_AVAILABLE", "").lower() in {"1", "true", "yes"}


def pytest_collection_modifyitems(config, items):
    """phase7_milestone 마커 박힌 test 들 자동 skip 조건 — 외부 자원 미가용 시."""
    skip_no_backend = pytest.mark.skip(reason="backend 미가용 — BACKEND_AVAILABLE=1 필요")
    skip_no_llm = pytest.mark.skip(reason="LLM 미가용 — LLM_AVAILABLE=1 필요")

    for item in items:
        if "phase7_milestone" not in item.keywords:
            continue
        if not os.environ.get("BACKEND_AVAILABLE"):
            item.add_marker(skip_no_backend)
        if "requires_llm" in item.keywords and not os.environ.get("LLM_AVAILABLE"):
            item.add_marker(skip_no_llm)
