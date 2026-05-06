from typing import Literal

from pydantic import BaseModel, Field


class SqlInferenceRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=20_000)
    statement_type_hint: str | None = Field(default=None, max_length=20)
    parameter_type: str | None = Field(default=None, max_length=200)
    result_type: str | None = Field(default=None, max_length=200)
    java_method_signature: str | None = Field(default=None, max_length=500)
    known_tables: list[str] = Field(default_factory=list, max_length=500)


class SqlInferenceResult(BaseModel):
    tables: list[str] = Field(default_factory=list, max_length=20)
    statement_type: Literal["SELECT", "INSERT", "UPDATE", "DELETE", "MERGE", "UNKNOWN"]
    confidence: Literal["HIGH", "MEDIUM", "LOW"]
    reasoning: str = Field(default="", max_length=400)
