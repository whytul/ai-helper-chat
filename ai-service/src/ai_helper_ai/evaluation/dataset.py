"""평가 데이터셋 로더 (JSON).

스키마:
  {
    "corpus": [{"id": str, "text": str, "payload": dict}, ...],
    "queries": [{"query": str, "relevant_ids": [str, ...]}, ...]
  }

corpus.id = 자연 키 (uuid5 변환은 ai-service 의 to_point_id). relevant_ids 도 같은 자연 키.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CorpusItem:
    id: str
    text: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class EvalQuery:
    query: str
    relevant_ids: list[str]


@dataclass(frozen=True)
class EvalDataset:
    corpus: list[CorpusItem]
    queries: list[EvalQuery]


def load_dataset(path: str | Path) -> EvalDataset:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    corpus = [
        CorpusItem(id=c["id"], text=c["text"], payload=c.get("payload", {}))
        for c in raw["corpus"]
    ]
    queries = [
        EvalQuery(query=q["query"], relevant_ids=list(q["relevant_ids"]))
        for q in raw["queries"]
    ]
    return EvalDataset(corpus=corpus, queries=queries)
