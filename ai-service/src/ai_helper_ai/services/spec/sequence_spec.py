"""W12 시퀀스 다이어그램 service (docs/eval/W12_sequence_design.md).

flow:
1. backend `/api/analyze/call-graph` 에 java_sources POST — multi-file resolve + 영속화
   (W4 부채 #13 closed 의존, branch feat/w4-multifile-callgraph).
2. 각 entry_point 별:
   a. backend `/api/analyze/callees/{fqId}` BFS traverse (visited set + max_depth).
   b. LLM 에 chain context 전달 → message labels JSON.
   c. validate_llm_output — new participant 차단 + Mermaid syntax 제거 + max_length (D57).
   d. Mermaid sequenceDiagram 합성.
3. ToC + 다이어그램 코드 블록 합쳐 markdown + GenerationMetadata.

D51 (c) 하이브리드 — chain 정형 truth + LLM label only. alt/loop Phase 2 (D55).
D59 trigger — label_fallback_rate ≥ 20% 시 num_ctx hotfix log warning.
"""

from __future__ import annotations

import json
import logging
import re
from collections import deque
from typing import Any

import httpx

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.sequence import (
    ChainEdge,
    GenerationMetadata,
    MessageLabel,
    SingleDiagram,
    SpecSequenceRequest,
    SpecSequenceResponse,
)

logger = logging.getLogger(__name__)

# Mermaid 키워드 — LLM label 에 섞이면 syntax 깨짐. word boundary 단위 제거.
# 1차 (D55) 는 alt/loop 미커버라 label 안에 들어오면 안 됨.
_MERMAID_KEYWORDS = (
    "alt",
    "loop",
    "opt",
    "par",
    "note",
    "rect",
    "else",
    "end",
    "and",
    "as",
    "activate",
    "deactivate",
)

_LABEL_MAX_LEN = 30  # description 화이트리스트 정신 (W8/W9 일관)
_LABEL_FALLBACK_TRIGGER = 0.2  # D59 — ≥ 20% 시 num_ctx hotfix 권고

# fqId → participant 슬러그 (Mermaid 참여자 식별자) — 캐피털/숫자/언더스코어만.
_PARTICIPANT_SAFE = re.compile(r"[^A-Za-z0-9_]")
_ANCHOR_PATTERN = re.compile(r"[^\w\s-]")


# ===== Backend =====


async def _index_call_graph(sources: list[str]) -> None:
    """backend `/api/analyze/call-graph` 호출 → multi-file resolve + 영속화.

    runId 미사용 — `/callees/{fqId}` 가 전체 edge DB 검색 (run-aware 아님). W17 운영 시
    누적 영속화 idempotent 처리 부채 (재인덱싱 시 동일 edge 중복 row — analysis_runs 별
    분리되어있어 데이터 무결성은 OK, 단 정리 정책 필요).
    """
    async with httpx.AsyncClient(
        base_url=settings.backend_base_url,
        timeout=settings.backend_timeout_s * 3,  # 큰 source set 분석 여유
    ) as client:
        resp = await client.post("/api/analyze/call-graph", json={"sources": sources})
        resp.raise_for_status()


async def _traverse_chain(
    client: httpx.AsyncClient, entry_fq_id: str, max_depth: int
) -> tuple[list[ChainEdge], int, bool, int]:
    """BFS traverse via `/callees/{fqId}`. visited set 으로 cycle 차단.

    Returns: (chain edges, actual_depth, truncated, backend_call_count).
    """
    chain: list[ChainEdge] = []
    visited: set[str] = set()
    backend_call_count = 0
    actual_depth = 0
    truncated = False

    queue: deque[tuple[str, int]] = deque([(entry_fq_id, 0)])
    while queue:
        fq_id, depth = queue.popleft()
        if fq_id in visited:
            continue
        visited.add(fq_id)
        if depth >= max_depth:
            truncated = True
            continue

        resp = await client.get(f"/api/analyze/callees/{fq_id}")
        resp.raise_for_status()
        backend_call_count += 1
        callees_raw = resp.json()

        for raw in callees_raw:
            callee_fq = raw["calleeFqId"]
            caller_fq = raw["callerFqId"]
            chain.append(
                ChainEdge(
                    from_fq_id=caller_fq,
                    to_fq_id=callee_fq,
                    from_participant=_participant(caller_fq),
                    to_participant=_participant(callee_fq),
                    method_name=_method_name(callee_fq),
                    kind=raw["kind"],
                    resolved=bool(raw.get("resolved", False)),
                )
            )
            if callee_fq not in visited:
                queue.append((callee_fq, depth + 1))

        actual_depth = max(actual_depth, depth + 1)

    return chain, actual_depth, truncated, backend_call_count


def _participant(fq_id: str) -> str:
    """fqId → display participant. {pkg}.{Type}.{method} → {Type}.

    `<init>` 메서드는 type fqId 가 fqId 의 prefix — rsplit 으로 분리 동작 동일.
    """
    parts = fq_id.rsplit(".", 1)
    if len(parts) != 2:
        return _PARTICIPANT_SAFE.sub("_", fq_id)
    type_fq = parts[0]
    short = type_fq.rsplit(".", 1)[-1]
    return _PARTICIPANT_SAFE.sub("_", short)


def _method_name(fq_id: str) -> str:
    """fqId 의 마지막 segment. `<init>` 그대로 보존."""
    return fq_id.rsplit(".", 1)[-1] if "." in fq_id else fq_id


# ===== LLM label =====


def _build_label_prompt(chain: list[ChainEdge]) -> str:
    chain_lines = [
        f"  [{i}] {e.from_participant} -> {e.to_participant}.{e.method_name}()"
        for i, e in enumerate(chain)
    ]
    return (
        "당신은 시퀀스 다이어그램의 message label 을 자연어로 보강하는 어시스턴트입니다.\n\n"
        "다음 호출 chain 의 각 edge 에 대해 짧은 자연어 label 을 응답하세요.\n"
        f"- 호출의 의미만 표현 (최대 {_LABEL_MAX_LEN}자, 명사구 — 예: '회원가입 요청', '사용자 영속화')\n"  # noqa: E501
        "- 새 참여자/메서드 도입 금지 — chain 에 있는 것만 참조\n"
        "- alt/loop/notes/par 같은 Mermaid 키워드 금지 (제어 흐름은 1차 미커버)\n"
        "- 코드에 없는 비즈니스 컨텍스트 추측 X — 메서드명에서 자연스러운 의미만\n\n"
        "응답은 반드시 JSON 형식 (다른 텍스트 X):\n"
        "{\n"
        '  "labels": [\n'
        '    {"edge_index": 0, "label": "..."},\n'
        "    ...\n"
        "  ]\n"
        "}\n\n"
        f"Chain ({len(chain)} edges):\n" + "\n".join(chain_lines)
    )


async def _call_llm_labels(chain: list[ChainEdge]) -> tuple[list[dict[str, Any]], bool]:
    """chain → LLM call → labels raw JSON list.

    Returns: (labels_raw, llm_failed). fail/parse error 시 빈 list + llm_failed=True
    (정형 chain 만 보존, 다이어그램은 label 없이 렌더 — fallback 가능).
    """
    prompt = _build_label_prompt(chain)
    try:
        client = get_client()
        resp = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": "당신은 JSON 형식만 응답하는 어시스턴트입니다."},
                {"role": "user", "content": prompt},
            ],
            temperature=0,  # 결정성 보강 (W11 일관)
            timeout=settings.llm_timeout_s,
            max_tokens=300,  # W17 D99
        )
    except Exception as e:
        logger.warning("sequence_spec: LLM label call failed: %s", e)
        return [], True

    content = resp.choices[0].message.content or ""
    # JSON 추출 — agent 답변에 텍스트 섞일 수 있음 (W11 crud_matrix 패턴).
    m = re.search(r"\{.*\}", content, re.DOTALL)
    if not m:
        logger.warning("sequence_spec: LLM response missing JSON block")
        return [], True
    try:
        parsed = json.loads(m.group(0))
    except json.JSONDecodeError as e:
        logger.warning("sequence_spec: LLM JSON parse failed: %s", e)
        return [], True
    raw = parsed.get("labels", [])
    if not isinstance(raw, list):
        return [], True
    return raw, False


def _validate_labels(
    chain: list[ChainEdge], raw_labels: list[dict[str, Any]]
) -> tuple[list[MessageLabel], int]:
    """D57 validate — new participant/method 차단 + Mermaid syntax 제거 + max_length.

    Returns: (valid labels, fallback_count). fallback_count 는 D59 trigger 측정값.
    """
    valid_participants = {e.from_participant for e in chain} | {e.to_participant for e in chain}
    valid_methods = {e.method_name for e in chain}
    valid_labels: list[MessageLabel] = []
    fallback_count = 0

    for raw in raw_labels:
        idx = raw.get("edge_index", -1)
        label = str(raw.get("label", "") or "").strip()

        # edge_index 범위 검증
        if not isinstance(idx, int) or not (0 <= idx < len(chain)):
            fallback_count += 1
            continue

        # Mermaid 키워드 제거 (word boundary, case-insensitive)
        for kw in _MERMAID_KEYWORDS:
            label = re.sub(rf"\b{kw}\b", "", label, flags=re.IGNORECASE)
        label = re.sub(r"\s+", " ", label).strip()

        # new participant/method 의심 차단 — PascalCase token (Capital+lowercase) 만 의심.
        # all-capital ("OK", "API", "JSON") 이나 한 글자 capital 은 type 이름 아님 → 차단 안 함.
        suspicious = [
            tok
            for tok in re.findall(r"\b[A-Z][a-z][a-zA-Z0-9_]*\b", label)
            if tok not in valid_participants and tok not in valid_methods
        ]
        if suspicious:
            fallback_count += 1
            label = ""  # fallback: 라벨 없이 fqId 만 표시

        label = label[:_LABEL_MAX_LEN]
        valid_labels.append(MessageLabel(edge_index=idx, label=label))

    return valid_labels, fallback_count


# ===== Mermaid render =====


def _render_mermaid(chain: list[ChainEdge], labels: list[MessageLabel]) -> str:
    """Mermaid sequenceDiagram syntax 합성.

    참여자 등록 순서 보존 (등장 순) — 시각적 일관성. unresolved edge 는 점선 (-->>) 로 표시.
    """
    if not chain:
        return "sequenceDiagram\n    %% (no chain edges)\n"

    participants: list[str] = []
    seen: set[str] = set()
    for e in chain:
        for p in (e.from_participant, e.to_participant):
            if p not in seen:
                seen.add(p)
                participants.append(p)

    label_by_idx = {lab.edge_index: lab.label for lab in labels if lab.label}

    lines = ["sequenceDiagram"]
    for p in participants:
        lines.append(f"    participant {p}")

    for i, e in enumerate(chain):
        label = label_by_idx.get(i, "")
        suffix = f" [{label}]" if label else ""
        arrow = "->>" if e.resolved else "-->>"  # unresolved = 점선
        lines.append(
            f"    {e.from_participant}{arrow}{e.to_participant}: {e.method_name}(){suffix}"
        )  # noqa: E501

    return "\n".join(lines)


# ===== Markdown =====


def _slugify(text: str) -> str:
    s = text.lower().strip()
    s = _ANCHOR_PATTERN.sub("", s)
    s = re.sub(r"\s+", "-", s)
    return s


def _compose_markdown(diagrams: list[SingleDiagram], meta: GenerationMetadata) -> str:
    lines = ["# 시퀀스 다이어그램", "", "## 목차", ""]
    for d in diagrams:
        anchor = _slugify(d.entry_point)
        lines.append(f"- [{d.entry_point}](#{anchor})")
    lines.append("")

    for d in diagrams:
        lines.append(f"## {d.entry_point}")
        lines.append("")
        lines.append("```mermaid")
        lines.append(d.mermaid)
        lines.append("```")
        lines.append("")
        lines.append(
            f"_actual_depth: {d.actual_depth}, truncated: {d.truncated}, "
            f"chain edges: {len(d.chain)}_"
        )
        lines.append("")

    # 전체 메타 footer
    lines.append("---")
    lines.append("")
    lines.append("**Generation Metadata**")
    lines.append("")
    lines.append(f"- LLM calls: {meta.llm_calls}")
    lines.append(f"- Backend calls: {meta.backend_calls}")
    lines.append(
        f"- Label fallback: {meta.label_fallback_count}/{meta.label_total_count} "
        f"({meta.label_fallback_rate * 100:.1f}%)"
    )
    lines.append(f"- Max depth reached: {meta.actual_max_depth}")
    lines.append(f"- Truncated entries: {meta.truncated_count}/{len(diagrams)}")
    if meta.llm_fallback_used:
        lines.append("- ⚠️ LLM fallback used (some labels missing)")

    return "\n".join(lines)


# ===== Entry =====


async def generate_sequence_diagram(req: SpecSequenceRequest) -> SpecSequenceResponse:
    """W12 entry — multi-file 분석 → entry 별 chain traverse + label 보강 + Mermaid.

    Raises:
        ValueError: backend 호출 실패 (5xx, timeout, parse) — router 가 400 매핑.
    """
    # 1. backend multi-file resolve + 영속화 (W4 부채 #13 closed 의존).
    try:
        await _index_call_graph(req.java_sources)
    except (httpx.HTTPError, httpx.TimeoutException) as e:
        raise ValueError(f"backend call-graph indexing failed: {e}") from e

    diagrams: list[SingleDiagram] = []
    meta = GenerationMetadata()

    # 2. 각 entry 별 traverse + label + render. backend client 재사용 (connection pool).
    async with httpx.AsyncClient(
        base_url=settings.backend_base_url,
        timeout=settings.backend_timeout_s,
    ) as client:
        for entry in req.entry_points:
            try:
                chain, actual_depth, truncated, backend_calls = await _traverse_chain(
                    client, entry, req.max_depth
                )
            except (httpx.HTTPError, httpx.TimeoutException) as e:
                raise ValueError(f"backend traverse failed for {entry}: {e}") from e

            meta.backend_calls += backend_calls
            meta.actual_max_depth = max(meta.actual_max_depth, actual_depth)
            if truncated:
                meta.truncated_count += 1

            if chain:
                raw_labels, llm_failed = await _call_llm_labels(chain)
                meta.llm_calls += 1
                if llm_failed:
                    meta.llm_fallback_used = True
                valid_labels, fallback_count = _validate_labels(chain, raw_labels)
                meta.label_total_count += len(raw_labels)
                meta.label_fallback_count += fallback_count
            else:
                valid_labels = []

            mermaid = _render_mermaid(chain, valid_labels)
            diagrams.append(
                SingleDiagram(
                    entry_point=entry,
                    chain=chain,
                    labels=valid_labels,
                    mermaid=mermaid,
                    actual_depth=actual_depth,
                    truncated=truncated,
                )
            )

    # label fallback rate + D59 trigger.
    if meta.label_total_count > 0:
        meta.label_fallback_rate = meta.label_fallback_count / meta.label_total_count
    if meta.label_fallback_rate >= _LABEL_FALLBACK_TRIGGER:
        logger.warning(
            "sequence_spec: label fallback %d/%d (≥%.0f%%) — D59 trigger: num_ctx hotfix 권장 "
            "(Modelfile gemma4-e4b-16k 등록 + LLM_MODEL 변경)",
            meta.label_fallback_count,
            meta.label_total_count,
            _LABEL_FALLBACK_TRIGGER * 100,
        )

    markdown = _compose_markdown(diagrams, meta)
    return SpecSequenceResponse(diagrams=diagrams, markdown=markdown, generation_metadata=meta)
