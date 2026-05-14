"""W11 CRUD 매트릭스 — W7 agent 활용 + 매핑 파싱 + 매트릭스 합성.

flow (docs/eval/W11_crud_matrix_design.md):
1. entity 목록 결정 (req.entities 또는 자동 발견 — 1차는 명시 필수).
2. 각 entity 별 agent_service.run 호출 — search_code + get_call_chain 으로 controller method 매핑.
3. agent 응답(JSON) 파싱 → ControllerMethodRef list 추출.
4. confidence 휴리스틱 계산 (search top score / call_chain resolved / iter count / label match).
5. 매트릭스 dict 합성 + Markdown.

D43 결정: 순수 agent. confidence 는 측정 metric 영향 X(D45).
"""

from __future__ import annotations

import json
import logging
import re

from ai_helper_ai.schemas.agent import AgentRequest
from ai_helper_ai.schemas.crud_matrix import (
    ControllerMethodRef,
    CrudMatrixCell,
    CrudOperation,
    GenerationMetadata,
    SpecCrudMatrixRequest,
    SpecCrudMatrixResponse,
)
from ai_helper_ai.services.agent import service as agent_service

logger = logging.getLogger(__name__)

# 매트릭스에 들어갈 CRUD operation 순서 — Markdown 헤더 일관.
_OPERATIONS: tuple[str, ...] = ("create", "read", "update", "delete")

# 휴리스틱 라벨링 — D46. 정답 dataset 생성 + confidence 의 label_signal.
_AUTO_LABEL_PATTERNS: dict[str, re.Pattern[str]] = {
    "create": re.compile(r"^(create|add|register|insert|save)", re.IGNORECASE),
    "read": re.compile(r"^(find|get|list|search|fetch|retrieve)", re.IGNORECASE),
    "update": re.compile(r"^(update|modify|edit|change)", re.IGNORECASE),
    "delete": re.compile(r"^(delete|remove|destroy)", re.IGNORECASE),
}


def auto_label(method_name: str) -> str:
    """method name 패턴 → CRUD 라벨. 미매칭 = 'unknown' (Phase 2 부채)."""
    for op, pattern in _AUTO_LABEL_PATTERNS.items():
        if pattern.match(method_name):
            return op
    return "unknown"


# ===== confidence 휴리스틱 (D45) =====


def compute_confidence(
    search_top1_score: float,
    call_chain_resolved: bool,
    tool_call_count: int,
    method_name_label: str,
) -> float:
    """4 신호 가중합. accuracy 영향 X — calibration·디버깅용 메타.

    가중치는 시작값 — W11 측정 후 정답 cell의 평균 vs 오답 cell의 평균 비교로 조정.
    """
    score_signal = max(0.0, search_top1_score - 0.5) * 2  # 0~1
    chain_signal = 0.3 if call_chain_resolved else 0.0
    label_signal = 0.2 if method_name_label != "unknown" else 0.0
    iter_penalty = -0.1 if tool_call_count > 3 else 0.0
    confidence = score_signal * 0.4 + chain_signal + label_signal + iter_penalty
    return max(0.0, min(1.0, confidence))


# ===== Agent 호출 =====


def _build_prompt(entity: str) -> str:
    return (
        f"Map all controller methods that handle CRUD operations for the `{entity}` entity. "
        "Use search_code to find the controller methods first, then get_call_chain to verify "
        "they interact with the entity. Classify each method as one of: "
        "create, read, update, delete.\n\n"
        "Respond ONLY in this JSON format (no other text):\n"
        "{\n"
        '  "create": [{"controller_class": "...", "method_name": "...", '
        '"http_method": "POST|GET|PUT|DELETE", "path": "..."}],\n'
        '  "read": [...],\n'
        '  "update": [...],\n'
        '  "delete": [...]\n'
        "}\n\n"
        "If no controller method exists for an operation, return an empty list. "
        "Do NOT fabricate methods that don't exist in the search results."
    )


# search_code tool 의 result_summary 에서 score 추출 — agent 의 tools.py 의 line 포맷:
# "[N] id=... | function_id=... | score=0.876\n    snippet"
_SEARCH_SCORE_RE = re.compile(r"score=([0-9.]+)")


def _extract_top1_score(tool_calls: list) -> float:
    """첫 search_code 호출의 result_summary 에서 top-1 score 추출. 없으면 0."""
    for tc in tool_calls:
        if tc.tool_name == "search_code":
            m = _SEARCH_SCORE_RE.search(tc.result_summary or "")
            if m:
                try:
                    return float(m.group(1))
                except ValueError:
                    return 0.0
    return 0.0


def _call_chain_resolved(tool_calls: list) -> bool:
    """get_call_chain 호출이 비어있지 않은 결과 반환했는지."""
    return any(tc.tool_name == "get_call_chain" and tc.result_size > 0 for tc in tool_calls)


# ===== Agent 응답 파싱 =====


def _parse_agent_answer(answer: str) -> dict[str, list[dict]]:
    """agent 답변에서 JSON 추출 → {operation: [{method ref}, ...]} dict.

    답변 본문에 JSON 외 텍스트(설명 등) 섞일 수 있음 — `{` ... `}` 블록 찾아 parse.
    실패 시 빈 dict (모든 operation 빈 list 로 합성).
    """
    # 가장 바깥 `{` ... `}` 블록 추출 (greedy).
    m = re.search(r"\{.*\}", answer, re.DOTALL)
    if not m:
        return {op: [] for op in _OPERATIONS}
    try:
        parsed = json.loads(m.group(0))
    except json.JSONDecodeError:
        return {op: [] for op in _OPERATIONS}
    # operation 별 list — 미명시 또는 잘못된 키는 빈 list.
    result: dict[str, list[dict]] = {op: [] for op in _OPERATIONS}
    for op in _OPERATIONS:
        v = parsed.get(op, [])
        if isinstance(v, list):
            result[op] = v
    return result


def _to_method_ref(raw: dict, confidence: float) -> ControllerMethodRef | None:
    """raw dict → ControllerMethodRef. 필수 필드 누락 시 None (skip)."""
    try:
        return ControllerMethodRef(
            controller_class=str(raw["controller_class"]),
            method_name=str(raw["method_name"]),
            http_method=str(raw["http_method"]),
            path=str(raw["path"]),
            confidence=confidence,
        )
    except (KeyError, TypeError, ValueError):
        return None


# ===== Markdown =====


_ANCHOR_PATTERN = re.compile(r"[^\w\s-]")


def _slugify(text: str) -> str:
    s = text.lower().strip()
    s = _ANCHOR_PATTERN.sub("", s)
    s = re.sub(r"\s+", "-", s)
    return s


def _render_cell(cell: CrudMatrixCell) -> str:
    """Markdown 표 cell — controller method 들 list. 빈 cell 은 '∅'."""
    if not cell.controller_methods:
        return "∅"
    parts = [
        f"`{m.controller_class}.{m.method_name}` ({m.http_method} {m.path})"
        for m in cell.controller_methods
    ]
    return "<br>".join(parts)


def _render_markdown(matrix: dict[str, dict[str, CrudMatrixCell]], entities: list[str]) -> str:
    lines: list[str] = ["# CRUD Matrix", ""]
    lines.append("Entity × CRUD operation. 빈 cell(∅) = controller 미발견 (정상 — 모든 entity 가 ")
    lines.append("controller 노출되진 않음).")
    lines.append("")

    # 매트릭스 표
    lines.append("| Entity | Create | Read | Update | Delete |")
    lines.append("|---|---|---|---|---|")
    for e in entities:
        row = matrix.get(e, {})
        cells = [
            _render_cell(row.get(op, CrudMatrixCell(operation=CrudOperation(op))))
            for op in _OPERATIONS
        ]
        lines.append(f"| **{e}** | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} |")
    lines.append("")

    # ToC
    lines.append("## Per-Entity Detail")
    lines.append("")
    for e in entities:
        lines.append(f"- [{e}](#{_slugify(e)})")
    lines.append("")

    # 상세
    for e in entities:
        lines.append(f"### {e}")
        lines.append("")
        row = matrix.get(e, {})
        any_filled = False
        for op in _OPERATIONS:
            cell = row.get(op, CrudMatrixCell(operation=CrudOperation(op)))
            if not cell.controller_methods:
                continue
            any_filled = True
            lines.append(f"**{op.upper()}**")
            for ref in cell.controller_methods:
                lines.append(
                    f"- `{ref.controller_class}.{ref.method_name}` — "
                    f"{ref.http_method} {ref.path} _(confidence: {ref.confidence:.2f})_"
                )
            lines.append("")
        if not any_filled:
            lines.append("_(no controller methods found — 빈 row)_")
            lines.append("")

    return "\n".join(lines)


# ===== Entry =====


async def generate_crud_matrix(req: SpecCrudMatrixRequest) -> SpecCrudMatrixResponse:
    """W11 entry — entity 별 agent 호출 + 매핑 파싱 + 매트릭스 합성."""
    if not req.entities:
        raise ValueError(
            "W11 1차: entities 명시 필수 (자동 발견은 Phase 2 부채). "
            "예: entities=['User', 'Order', ...]"
        )

    matrix: dict[str, dict[str, CrudMatrixCell]] = {}
    iteration_totals = 0
    stopped_reasons: dict[str, int] = {}
    agent_calls = 0

    for entity in req.entities:
        agent_calls += 1
        prompt = _build_prompt(entity)
        # collection 은 호출자 가정 — w7_corpus 통합 또는 별도. 1차는 'code_chunks' default.
        # 평가는 monkey-patch fixture 로 우회.
        agent_res = await agent_service.run(
            AgentRequest(
                collection="code_chunks",
                query=prompt,
                max_iterations=5,
                include_reasoning=False,
            )
        )

        iteration_totals += agent_res.iterations
        reason_key = agent_res.stopped_reason.value
        stopped_reasons[reason_key] = stopped_reasons.get(reason_key, 0) + 1

        # 매핑 파싱.
        parsed = _parse_agent_answer(agent_res.answer)

        # confidence 휴리스틱 계산용 신호 추출.
        top1_score = _extract_top1_score(agent_res.tool_calls)
        chain_ok = _call_chain_resolved(agent_res.tool_calls)
        tool_count = len(agent_res.tool_calls)

        # entity 의 매트릭스 row 구성.
        row: dict[str, CrudMatrixCell] = {}
        for op in _OPERATIONS:
            refs: list[ControllerMethodRef] = []
            for raw in parsed.get(op, []):
                method_name = str(raw.get("method_name", ""))
                label = auto_label(method_name)
                conf = compute_confidence(top1_score, chain_ok, tool_count, label)
                ref = _to_method_ref(raw, conf)
                if ref is not None:
                    refs.append(ref)
            row[op] = CrudMatrixCell(operation=CrudOperation(op), controller_methods=refs)
        matrix[entity] = row

    # Markdown.
    markdown = _render_markdown(matrix, req.entities)

    # Metadata.
    metadata = GenerationMetadata(
        agent_calls=agent_calls,
        avg_iterations=iteration_totals / agent_calls if agent_calls else 0.0,
        stopped_reason_dist=stopped_reasons,
    )
    # D48 trigger — token_budget ≥ 20% 시 hotfix 권고 (log only — 자동 조치 X).
    token_budget_count = stopped_reasons.get("token_budget", 0)
    if agent_calls and token_budget_count / agent_calls >= 0.2:
        logger.warning(
            "crud_matrix: token_budget stopped %d/%d (≥20%%) — D48 trigger: num_ctx hotfix 권장 "
            "(Modelfile gemma4-e4b-16k 등록 + LLM_MODEL 변경)",
            token_budget_count,
            agent_calls,
        )

    return SpecCrudMatrixResponse(markdown=markdown, matrix=matrix, generation_metadata=metadata)
