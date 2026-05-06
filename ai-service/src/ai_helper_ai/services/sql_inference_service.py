import json
import logging

from pydantic import ValidationError

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.sql_inference import SqlInferenceRequest, SqlInferenceResult

log = logging.getLogger(__name__)


SYSTEM_PROMPT = (
    "당신은 SQL 분석가다. 입력된 SQL이 동적 태그 흔적(<if>/<where>/<foreach>)으로 "
    "망가졌거나 파서가 거부한 SQL일 수 있다. 가능한 모든 실행 분기를 통합해 최종적으로 "
    "만질 수 있는 테이블만 추출하라.\n\n"
    "규칙:\n"
    "1. 절대 존재하지 않는 테이블 이름을 만들지 말라.\n"
    "2. SQL 안에서 명시적으로 참조한 테이블만 나열하라 (별칭은 실제 이름으로).\n"
    "3. known_tables 가 비어있지 않으면 그 안의 이름을 우선 사용한다.\n"
    "4. 확신도(confidence):\n"
    "   - HIGH: 모든 분기에서 동일한 테이블 집합만 등장.\n"
    "   - MEDIUM: 분기 따라 다른 테이블 가능, 그러나 텍스트에 명시적으로 적혀있음.\n"
    "   - LOW: 텍스트가 불분명해 추정에 가까움.\n"
    "5. 응답은 반드시 JSON 객체만이며, 자연어 설명을 추가하지 말라."
)


_RESPONSE_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": ["tables", "statement_type", "confidence", "reasoning"],
    "properties": {
        "tables": {
            "type": "array",
            "maxItems": 20,
            "items": {"type": "string"},
        },
        "statement_type": {
            "type": "string",
            "enum": ["SELECT", "INSERT", "UPDATE", "DELETE", "MERGE", "UNKNOWN"],
        },
        "confidence": {"type": "string", "enum": ["HIGH", "MEDIUM", "LOW"]},
        "reasoning": {"type": "string", "maxLength": 400},
    },
}


class SqlInferenceError(Exception):
    pass


def _user_prompt(req: SqlInferenceRequest) -> str:
    parts: list[str] = []
    if req.statement_type_hint:
        parts.append(f"statement type hint (XML 태그 기준): {req.statement_type_hint}")
    if req.parameter_type:
        parts.append(f"parameter type: {req.parameter_type}")
    if req.result_type:
        parts.append(f"result type: {req.result_type}")
    if req.java_method_signature:
        parts.append(f"java method signature: {req.java_method_signature}")
    if req.known_tables:
        parts.append(
            f"known tables (참고용, 이 외에는 새로 만들지 말 것): {', '.join(req.known_tables)}"
        )
    parts.append("\nSQL:\n" + req.sql)
    parts.append(
        '\n다음 JSON 객체로만 응답하라:\n{"tables": [], "statement_type": "...", '
        '"confidence": "...", "reasoning": "..."}'
    )
    return "\n".join(parts)


async def infer(req: SqlInferenceRequest) -> SqlInferenceResult:
    """LLM 기반 SQL 추론. provider JSON 스키마 강제 + pydantic 재검증 + 1회 재시도."""
    client = get_client()
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _user_prompt(req)},
    ]

    return await _call_with_retry(client, messages)


async def _call_with_retry(client, messages: list[dict], attempt: int = 0) -> SqlInferenceResult:
    try:
        completion = await client.chat.completions.create(
            model=settings.llm_model,
            messages=messages,
            temperature=0.0,
            extra_body={"format": _RESPONSE_SCHEMA},
        )
    except Exception as exc:
        raise SqlInferenceError(f"LLM upstream error: {exc}") from exc

    raw = completion.choices[0].message.content or ""
    try:
        data = json.loads(raw)
        return SqlInferenceResult(**data)
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        if attempt >= 1:
            raise SqlInferenceError(
                f"LLM response failed schema validation after retry: {exc}"
            ) from exc
        log.warning("SQL inference response invalid, retrying with feedback: %s", exc)
        retry_messages = messages + [
            {"role": "assistant", "content": raw},
            {
                "role": "user",
                "content": (
                    f"이전 응답이 스키마 검증에 실패했다 (사유: {exc}). "
                    "주어진 JSON 스키마를 정확히 따라 다시 출력하라."
                ),
            },
        ]
        return await _call_with_retry(client, retry_messages, attempt + 1)
