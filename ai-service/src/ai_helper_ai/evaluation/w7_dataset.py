"""W7 (b2) agentic dataset 로더 + sanity check.

W6-1D 의 단순 EvalDataset 과 별도 — call_edges + Tier·expected_tool_pattern 필드 포함.
single source of truth: w7_dataset.json (corpus + call_edges + queries 한 파일).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# 청크 자연 키의 type prefix — tools.py 의 chunk_id_to_function_id 와 동일 규약.
_JAVA_METHOD_PREFIX = "java_method:"


@dataclass(frozen=True)
class W7CorpusItem:
    id: str
    text: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class W7CallEdge:
    callerFqId: str  # noqa: N815 — backend CallEdgeView 와 동일 필드명 유지.
    calleeFqId: str  # noqa: N815
    kind: str
    resolved: bool


@dataclass(frozen=True)
class W7Query:
    tier: int
    query: str
    # "search_only" | "search+callers" | "search+callees" | "search+both"
    expected_tool_pattern: str
    relevant_ids: list[str]


@dataclass(frozen=True)
class W7EvalDataset:
    corpus: list[W7CorpusItem]
    call_edges: list[W7CallEdge]
    queries: list[W7Query]


def load_w7_dataset(path: str | Path) -> W7EvalDataset:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    corpus = [
        W7CorpusItem(id=c["id"], text=c["text"], payload=c.get("payload", {}))
        for c in raw["corpus"]
    ]
    # call_edges 중 _external_comment 같은 메모 항목은 스킵.
    call_edges = [
        W7CallEdge(
            callerFqId=e["callerFqId"],
            calleeFqId=e["calleeFqId"],
            kind=e["kind"],
            resolved=e["resolved"],
        )
        for e in raw.get("call_edges", [])
        if "callerFqId" in e
    ]
    queries = [
        W7Query(
            tier=q["tier"],
            query=q["query"],
            expected_tool_pattern=q["expected_tool_pattern"],
            relevant_ids=list(q["relevant_ids"]),
        )
        for q in raw["queries"]
    ]
    return W7EvalDataset(corpus=corpus, call_edges=call_edges, queries=queries)


def chunk_id_to_function_id(chunk_id: str) -> str:
    """W6-1C-1 자연 키 → W4 call graph fqId. tools.py 와 동일 규약."""
    if chunk_id.startswith(_JAVA_METHOD_PREFIX):
        return chunk_id[len(_JAVA_METHOD_PREFIX):]
    return chunk_id


def find_callers(edges: list[W7CallEdge], callee_fqid: str) -> list[W7CallEdge]:
    """fixture call_edges 에서 calleeFqId 매칭. backend findCallers 와 동일 의미."""
    return [e for e in edges if e.calleeFqId == callee_fqid]


def find_callees(edges: list[W7CallEdge], caller_fqid: str) -> list[W7CallEdge]:
    """fixture call_edges 에서 callerFqId 매칭. backend findCallees 와 동일 의미."""
    return [e for e in edges if e.callerFqId == caller_fqid]


# === Sanity check ===
# dataset 의 corpus id 들이 가상 .java 파일에 실제 정의된 메서드인지 검증.
# 작성 중 실수 잡는 한 줄 가드 — fixture 로드 시 호출.

# 메서드 정의 시그니처 정규식 — "...{visibility} {return_type} {name}(...){"
_METHOD_DEF_RE = re.compile(r"\b(\w+)\s*\(", re.MULTILINE)


def check_dataset_java_consistency(
    dataset: W7EvalDataset, java_dir: str | Path
) -> None:
    """corpus 의 각 method (fqId 의 마지막 부분 메서드명) 이 java 파일에 등장하는지 검증.

    엄격한 AST 파싱이 아닌 단순 grep — 작은 5 파일이라 false positive 위험 낮음.
    불일치 시 ValueError raise — eval test 시작 전 fail.
    """
    java_path = Path(java_dir)
    java_text = "".join(p.read_text() for p in java_path.glob("*.java"))
    method_names = set(_METHOD_DEF_RE.findall(java_text))

    for item in dataset.corpus:
        fqid = chunk_id_to_function_id(item.id)
        # fqId 의 마지막 .x(...) 의 x 추출.
        m = re.search(r"\.(\w+)\([^)]*\)$", fqid)
        if m is None:
            raise ValueError(f"corpus id 형식 비정상: {item.id}")
        method_name = m.group(1)
        if method_name not in method_names:
            raise ValueError(
                f"corpus id {item.id!r} 의 메서드명 {method_name!r} 가 "
                f"{java_dir} 의 .java 파일에 없음 — dataset / .java 불일치"
            )

    # call_edges 의 caller/callee 메서드도 java 파일에 정의돼 있는지 (internal resolved 만).
    for edge in dataset.call_edges:
        if not edge.resolved:
            continue
        for fqid in (edge.callerFqId, edge.calleeFqId):
            m = re.search(r"\.(\w+)\([^)]*\)$", fqid)
            if m is None:
                raise ValueError(f"call_edge fqId 형식 비정상: {fqid}")
            method_name = m.group(1)
            if method_name not in method_names:
                raise ValueError(
                    f"call_edge fqId {fqid!r} 의 메서드명 {method_name!r} 가 "
                    f"{java_dir} 의 .java 파일에 없음 — dataset / .java 불일치"
                )
