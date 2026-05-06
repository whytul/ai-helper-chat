from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.chat import ChatRequest, ChatResponse


class LLMUpstreamError(Exception):
    pass


async def chat(req: ChatRequest) -> ChatResponse:
    client = get_client()
    model = req.model or settings.llm_model
    try:
        completion = await client.chat.completions.create(
            model=model,
            messages=[m.model_dump() for m in req.messages],
            temperature=req.temperature,
        )
    except Exception as exc:
        raise LLMUpstreamError(str(exc)) from exc

    content = completion.choices[0].message.content or ""
    return ChatResponse(content=content, model=model)
