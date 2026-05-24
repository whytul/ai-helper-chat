# ai-helper-chat fork 1차 design

작성: 2026-05-25
상태: 본 매듭 박힘 — 본격 cleanup·구현 = 별 세션.
본 repo: `whytul/ai-helper-chat` (https://github.com/whytul/ai-helper-chat)
upstream: `whytul/ai-helper` (산출물 platform 본질)

본 문서 = **ai-helper-chat 의 첫 design 매듭**. 일반 도메인 RAG 챗봇 (사내 매뉴얼/위키 등) fork.

---

## § 0 Self-check

1. **본질 axis** — 일반 도메인 RAG 챗봇. 본 프로젝트 (ai-helper) 의 산출물 platform 본질 제거 + 챗봇 본질 강조. W6 RAG + W7 Agentic + D11 SSE + W16 UI 자산 80% 재사용.
2. **미커버 axis** — 본 프로젝트 산출물 platform (W8~W15 + § 3.x), Java 분석 (W3~W5) = 모두 제거. MCP (운영 진입 후), 개인화 권한 layer (Phase 2~3).
3. **사용자 가치 단계** — *1차 = 사내 매뉴얼/위키 RAG*. 운영 안정 후 1 도메인씩 확장. 개인화 + 권한 = Phase 2~3 (운영 1~2년 후).
4. **기술 데모 매듭 아님** — 본 프로젝트 자산 답습 + chatbot 본질 박음. 단순 fork ≠ 풀세트 개인화 챗봇. 단계 박힘.

---

## § 1 본질 / 배경

### 1.1 fork 배경

본 프로젝트 (`whytul/ai-helper`) 매듭 흐름:
- platform 매듭 6/7 박힘 (§ 3.2~§ 3.7) + 별 매듭 2 (W_functional_scope + W_requirement_traceability) + sample 3개
- 산출물 platform 본질 = SI 산출물 자동 생성 + 양식 + 메타 + 묶음 + 검수 + archive + 추적성

본 fork (`whytul/ai-helper-chat`) 본질:
- **일반 도메인 RAG 챗봇** = 사내 매뉴얼/위키 검색 + 답변
- 산출물 platform 자산 = **제거** (W8~W15 + § 3.x docs + samples)
- Java 분석 자산 = **제거** (W3~W5, backend 별 모듈 또는 폐기)
- 챗봇 본질 자산 = **답습** (W6 RAG + W7 Agentic + D11 SSE + W16 UI)

### 1.2 fork 흐름 (사용자 결정 박힘)

| 단계 | 박힘 |
|---|---|
| 1. 본 프로젝트 → 별 repo (`ai-helper-chat`) | ✓ 박힘 (commit `86d7cbf` — workflow 박힘 제거 + push) |
| 2. design 박음 (본 문서) | ✓ 본 매듭 |
| 3. cleanup 구현 (제거 + 정정 + 신규) | 별 세션 |
| 4. 1차 sample corpus + 검증 | 별 세션 |
| 5. deploy + 운영 검증 | 운영 진입 후 |

### 1.3 본 프로젝트 자산 분류 (재사용 ~70%)

| 자산 | 본질 | 재사용 % |
|---|---|---|
| W6 RAG (bge-m3 + Qdrant + reranker) | 챗봇 핵심 | 100% |
| W7 Agentic (tool calling loop) | 챗봇 강력 | 100% |
| D9 ask + D11 SSE | endpoint 형식 | 100% |
| W16 UI MVP (React + SSE + citations + Markdown + Mermaid) | UI 본질 | 90% |
| OTel + 보안 토대 | production 친화 | 100% |
| W3~W5 정형 분석 (Java) | **제거** | 0% |
| W8~W15 산출물 endpoint | **제거** | 0% |
| § 3.x platform 매듭 docs | **제거** | 0% |

### 1.4 8 axis 컨펌 (2026-05-25)

| axis | 결정 | 본질 |
|---|---|---|
| 1 — chunk extractor | Document chunk extractor (.md 1차) | Java → Document 정정 |
| 2 — 문서 형식 (corpus) | (A) .md 1차 + Phase 2 .pdf/.docx/HTML | 단순 + 확장 |
| 3 — citation 형식 | `document_path:section` (file_path:line 정정) | Markdown native |
| 4 — chunk 전략 | heading 기반 (H1/H2/H3 단위) | semantic 유지 |
| 5 — tool registry | search_doc 만 1차 + Phase 2 외부 tool | 단순 |
| 6 — multi-turn context | stateless 1차 + Phase 2 session history | ask endpoint 답습 |
| 7 — 메타 enrichment | path + heading + 작성일 1차 + Phase 2 풀세트 | 단순 |
| 8 — UI 본질 | AskPanel 답습 + Sidebar 산출물 메뉴 제거 | 90% 재사용 |

---

## § 2 axis 1 — Document chunk extractor

**박힘**: Markdown heading 기반 chunk (.md 1차).

### 2.1 본 프로젝트 자산 정정

본 프로젝트 박힘:
```python
# 본 프로젝트 (제거 대상)
class JavaSourceChunkExtractor:
    def extract(self, source: str) -> list[Chunk]:
        """JavaParser → class/method 단위 chunk."""
```

fork 정정:
```python
# 신규
class DocumentChunkExtractor:
    def extract(self, content: str, doc_path: str) -> list[Chunk]:
        """Markdown heading (H1/H2/H3) 단위 chunk."""
        sections = parse_markdown_headings(content)
        return [
            Chunk(
                natural_key=f"doc:{doc_path}:section:{section.anchor}",
                text=section.body,
                payload={
                    "doc_path": doc_path,
                    "section_title": section.title,
                    "heading_level": section.level,
                    "anchor": section.anchor,
                    "section_path": section.full_path,  # 예: "User Guide > Authentication > OAuth"
                },
            )
            for section in sections
        ]
```

### 2.2 자연 키 spec

본 프로젝트 박힘 (Java):
- `java_class:{fqn}` / `java_method:{fqn}.{name}({paramTypes})`

fork 정정 (Document):
- `doc:{relative_path}:section:{anchor}` (예: `doc:user-guide/auth.md:section:oauth-flow`)
- line 미포함 (코드 이동에 멱등 = section 이동에 멱등 답습)

### 2.3 chunk 크기 정책

| section 크기 | 동작 |
|---|---|
| 작음 (< 200 token) | 인접 section 박힘 합침 (heading 만 박힌 빈 section 회피) |
| 적정 (200~2000 token) | 1 chunk 그대로 |
| 큼 (> 2000 token) | sub-section (H3) 단위 split, 또는 paragraph 단위 추가 split |

### 2.4 Phase 2 — 다른 format

| format | parser | Phase |
|---|---|---|
| `.md` | markdown-it-py (본 프로젝트 vendor 답습) | 1차 ✅ |
| `.pdf` | pypdf 또는 unstructured | Phase 2 |
| `.docx` | python-docx (본 프로젝트 vendor 답습) | Phase 2 |
| HTML | beautifulsoup4 | Phase 2 |
| Notion / Confluence export | 형식별 변환 (보통 .md 또는 .html export) | Phase 2 |

---

## § 3 axis 2 — 문서 형식 (corpus)

**박힘**: `.md` 1차 + Phase 2 multi-format.

### 3.1 1차 sample corpus 후보

| 후보 | 본질 | 즉시 박힘 가능? |
|---|---|---|
| 본 프로젝트 docs 자체 (`docs/eval/*.md` 등) | dogfooding ★ | ✓ (즉시) |
| Spring 공식 docs (`docs.spring.io`) | 외부 공개 + 실 매뉴얼 | ✓ (download) |
| 사내 매뉴얼 sample | 사내 본질 답습 | 사용자 박힘 후 |
| PetClinic README + wiki | 본 프로젝트 답습 (테스트 자산) | ✓ |

→ 1차 = **본 프로젝트 docs 자체** + Spring docs sample 자연.

### 3.2 ingestion 흐름

```
사용자 / cron / git hook
  ↓
POST /api/index/docs (multi-format wrapper)
  ↓
DocumentChunkExtractor (1차 .md only)
  ↓
bge-m3 embedding (dense + sparse)
  ↓
Qdrant upsert (W6-1B 답습)
```

---

## § 4 axis 3 — citation 형식

**박힘**: `document_path:section` (본 프로젝트 `file_path:line` 정정).

### 4.1 본 프로젝트 자산 정정

본 프로젝트 박힘 (`ai-helper-ui` 의 citation 카드):
```
[type: java_method]
com.example.OrderController.create
src/main/java/com/example/OrderController.java:42-58
```

fork 정정:
```
[type: document_section]
User Guide > Authentication > OAuth Flow
docs/user-guide/auth.md#oauth-flow
```

### 4.2 chunk type 정정

| 본 프로젝트 type | fork 정정 |
|---|---|
| `java_class` / `java_method` | `doc_section` |
| `controller_mapping` | (제거) |
| `mybatis_stmt` | (제거) |
| `jpa_entity` | (제거) |

### 4.3 UI 정정 영역

`ai-helper-ui/src/components/AskPanel.tsx` 안 citation 카드 렌더 logic 정정:
- type 배지 → `doc_section` (violet 또는 별 색)
- title → section_path (예: "User Guide > Authentication > OAuth Flow")
- locator → `document_path#anchor`
- extras chip → (제거)

---

## § 5 axis 4 — chunk 전략 (heading 기반)

**박힘**: Markdown heading (H1/H2/H3) 단위 chunk.

### 5.1 옵션 비교

| 옵션 | 본질 | 1차 채택 |
|---|---|---|
| (A) **heading 기반** ★ | H1/H2/H3 단위 split + semantic 유지 | ✅ |
| (B) naive token | ~500 token sliding window | △ (의미 단절) |
| (C) hybrid | heading + 큰 section = paragraph split | Phase 2 |

### 5.2 heading 기반 spec

```python
def parse_markdown_headings(content: str) -> list[Section]:
    """H1/H2/H3 단위 section split."""
    sections = []
    current_section = None
    current_path = []  # heading 위계 stack

    for line in content.split("\n"):
        match = re.match(r"^(#{1,3})\s+(.+)$", line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            # 위계 stack 정정
            current_path = current_path[:level-1] + [title]
            anchor = slugify(title)
            full_path = " > ".join(current_path)

            if current_section:
                sections.append(current_section)
            current_section = Section(
                level=level, title=title, anchor=anchor,
                full_path=full_path, body="",
            )
        elif current_section:
            current_section.body += line + "\n"

    if current_section:
        sections.append(current_section)
    return sections
```

### 5.3 H4 이하 박힘

1차 = H1/H2/H3 만. H4 이하 = section body 안 박힘 (별 chunk 박힘 X). Phase 2 옵션 (.

### 5.4 빈 section 처리

heading 만 박힌 빈 section (예: H2 title + 즉시 H3) = chunk 박힘 X. body 박힌 section 만 chunk.

---

## § 6 axis 5 — tool registry (search_doc 1차)

**박힘**: search_doc 만 1차 + Phase 2 외부 tool.

### 6.1 본 프로젝트 자산 정정

본 프로젝트 박힘 (W7 tool registry):
```python
tools = [search_code, get_call_chain]  # Java 특화
```

fork 정정:
```python
tools = [search_doc]  # 1차 = 검색만
```

### 6.2 search_doc tool spec

```python
class SearchDocTool(Tool):
    name = "search_doc"
    description = """
사내 매뉴얼/위키/docs 안 검색 (의미 유사도 + 키워드).
사용 시점: 사용자가 정보 박힘 질문 박을 때.
미사용 시점: 외부 정보 (날씨/계산기 등) 박힘 시 (= 본 tool 권한 X).
출력: top-N section + citation (document_path#anchor + section_path).
"""
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "검색 query"},
            "top_k": {"type": "integer", "description": "결과 개수", "default": 5},
        },
        "required": ["query"],
    }

    async def execute(self, user_context, query, top_k=5):
        # W6 search_service 답습
        results = await search_service.search(
            collection="docs",
            query=query,
            top_k=top_k,
            rerank=True,
        )
        return format_for_llm(results)
```

### 6.3 Phase 2 외부 tool 후보

| tool | 본질 | Phase |
|---|---|---|
| get_my_info (사용자 컨텍스트) | 개인화 1차 | Phase 2 |
| get_annual_leave (HR API) | 개인 동적 | Phase 2 |
| search_slack (사내 Slack) | 사내 시스템 | Phase 2 |
| get_calendar (사내 일정) | 동적 | Phase 2 |
| 계산기 / 날씨 / 외부 API | 일반 | Phase 3 |

---

## § 7 axis 6 — multi-turn context

**박힘**: stateless 1차 + Phase 2 session history.

### 7.1 옵션 비교

| 옵션 | 본질 | 1차 채택 |
|---|---|---|
| (A) **stateless 1차** | ask endpoint 그대로 — 매 query 독립 | ✅ |
| (B) session history (PostgreSQL) | multi-turn — 이전 대화 박힘 context | Phase 2 |
| (C) RAG retrieval 자체 답습 | 이전 query = chunk 박힘 + 검색 | ⭐ (특수 패턴) |

### 7.2 1차 stateless 본질

- 매 query = 본 프로젝트 D9 ask endpoint 답습 (`/api/ask?stream=true`)
- 이전 대화 박힘 X (사용자가 매 query 박음)
- 단순 + 검증 친화 + leak 위험 ↓

### 7.3 Phase 2 session history

```python
# Phase 2 spec
class ChatSession(BaseModel):
    session_id: str  # UUID
    user_id: str  # X-User-Id
    created_at: datetime
    last_active_at: datetime

class ChatMessage(BaseModel):
    session_id: str
    turn: int
    role: Literal["user", "assistant"]
    content: str
    citations: list[Citation] | None
    created_at: datetime

# PostgreSQL `chat_sessions` + `chat_messages` 테이블
# context window = 최근 N turn 박힘 (default N=5)
```

---

## § 8 axis 7 — 메타 enrichment

**박힘**: path + heading + 작성일 1차 + Phase 2 풀세트.

### 8.1 1차 payload spec

```python
class DocumentChunkPayload(BaseModel):
    # 본 프로젝트 자산 답습
    _text: str  # LLM context 본문
    _indexed_at: datetime
    _embedding_model: str  # "bge-m3"
    _model_version: str
    _token_count: int
    _ingestion_user: str  # audit
    # 신규 박힘
    doc_path: str
    section_title: str
    heading_level: int  # 1/2/3
    anchor: str
    section_path: str  # 위계 박힘 (예: "Guide > Auth > OAuth")
    doc_modified_at: datetime | None  # 문서 mtime (incremental re-index 자산)
```

### 8.2 Phase 2 풀세트 후보

| 메타 | 본질 | Phase |
|---|---|---|
| 작성자 | git blame 답습 또는 사내 시스템 lookup | Phase 2 |
| tag / 카테고리 | 사용자 박힘 또는 분류 LLM | Phase 2 |
| 권한 (`_acl`) | 권한 layer 박힌 후 | Phase 2~3 |
| 문서 신뢰도 (last_reviewed_at) | 사내 운영 매뉴얼 답습 | Phase 2 |
| 외부 URL (git remote deep-link) | UI 친화 | Phase 2 |

---

## § 9 axis 8 — UI 본질 (AskPanel 답습)

**박힘**: 본 프로젝트 AskPanel 답습 + Sidebar 산출물 메뉴 제거.

### 9.1 본 프로젝트 자산 정정

본 프로젝트 박힘 (`ai-helper-ui`):
- AskPanel ★★★ (SSE token streaming + citations + TTFB/TTFC/TTFT 측정 + abort + error)
- ErdPanel (제거 — 산출물 본질)
- Sidebar (산출물 메뉴 박힘 — 정정)
- Markdown + Mermaid 컴포넌트 (답습 — 답변 본문 박힘)

fork 정정:
- AskPanel → ChatPanel 로 이름 정정 (또는 그대로) — query input + answer 박힘 + citations 카드
- ErdPanel = 제거
- Sidebar = 산출물 메뉴 제거 + "대화 history" placeholder 박음 (Phase 2)
- Markdown + Mermaid = 답습

### 9.2 1차 UI scope

```
┌─────────────────────────────────────────┐
│  [logo] ai-helper-chat                  │
├──────────┬──────────────────────────────┤
│ Sidebar  │ ChatPanel                     │
│          │                               │
│ (Phase 2 │  ┌─────────────────────────┐ │
│  history)│  │ query input              │ │
│          │  └─────────────────────────┘ │
│          │                               │
│          │  answer (SSE streaming)       │
│          │  ┌─────────────────────────┐ │
│          │  │ Markdown + Mermaid       │ │
│          │  └─────────────────────────┘ │
│          │                               │
│          │  citations (1, 2, 3...)       │
│          │  [doc_section] User Guide... │
│          │  docs/user-guide/auth.md#oauth│
└──────────┴──────────────────────────────┘
```

### 9.3 정정 분량

| 영역 | 분량 |
|---|---|
| `Sidebar.tsx` — 산출물 메뉴 제거 + placeholder | -50줄 |
| `AskPanel.tsx` → 그대로 (citation 카드 정정만) | -30줄 / +20줄 |
| `ErdPanel.tsx` — 제거 | -200줄 |
| `lib/api.ts` — generateErd 제거 + askStream 답습 | -30줄 |
| Markdown + Mermaid 컴포넌트 — 답습 | 0 |
| **합산** | **-290줄 + 20줄** |

---

## § 10 schema + URL spec

### 10.1 schema (ai-service)

```python
# ai_helper_ai/schemas/document.py
class DocumentChunkPayload(BaseModel):
    doc_path: str
    section_title: str
    heading_level: int
    anchor: str
    section_path: str
    doc_modified_at: datetime | None

class IndexDocsRequest(BaseModel):
    project_id: str  # corpus 식별
    docs: list[DocumentInput]
    format: Literal["md"] = "md"  # 1차 .md only

class DocumentInput(BaseModel):
    doc_path: str  # 상대 경로
    content: str
    modified_at: datetime | None = None
```

### 10.2 URL spec (1차 변경)

| URL | 본 프로젝트 | fork 정정 |
|---|---|---|
| `POST /api/index/{file,controllers,mybatis,entities,...}` | Java 특화 | **제거** |
| `POST /api/index/docs` | — | **신규** (1차 .md only) |
| `POST /api/ask?stream=true` | D9 답습 | 답습 (변경 0) |
| `POST /api/agent?stream=true` | W7 답습 | 답습 + tool registry 정정 |
| `POST /api/search` | W6 답습 | 답습 (collection 다름) |
| `POST /api/spec/*` | 산출물 platform | **제거** |
| `POST /api/dev/*` | 산출물 platform | **제거** |

---

## § 11 cleanup 구현 분량 예상

| 작업 | 분량 |
|---|---|
| 산출물 endpoint 제거 (`routers/spec/` + `routers/dev/`) | -1500줄 |
| 산출물 service 제거 (`services/spec/` + `services/dev/`) | -1500줄 |
| Java 분석 자산 제거 (`analysis/` + chunk extractors) | -2000줄 |
| backend 디렉토리 제거 (또는 별 모듈로 격리) | -3000줄 |
| § 3.x platform 매듭 docs 제거 (`docs/eval/W16_*.md`) | -8000줄 docs |
| sample 디렉토리 제거 (`docs/eval/samples/`) | -2000줄 |
| ai-service `chunk_extractors/` 신규 (DocumentChunkExtractor) | +200줄 |
| ai-service `routers/index.py` — `/api/index/docs` 신규 | +100줄 |
| ai-service `tools/search_doc.py` — W7 답습 | +120줄 |
| ai-service `schemas/document.py` | +60줄 |
| ai-service `services/document_indexer.py` | +150줄 |
| Citation 정정 — backend payload 형식 | +50줄 |
| `ai-helper-ui/` — Sidebar 정정 + ErdPanel 제거 | -250줄 + 50줄 |
| README + fork 안내 | +100줄 |
| 단위 테스트 정정 + 신규 | +200줄 |
| **합산** | **신규 ~1030줄 + 제거 ~18250줄** |

→ **~1주 작업** (단계 박힘 + 검증).

---

## § 12 Phase 2 부채

| 부채 | 우선순위 |
|---|---|
| `.pdf` ingestion (pypdf/unstructured) | ⭐⭐⭐ (사내 매뉴얼 = PDF 박힌 환경 자연) |
| `.docx` ingestion (python-docx 자산 답습) | ⭐⭐ |
| HTML / Notion / Confluence export ingestion | ⭐ |
| multi-turn session history (PostgreSQL) | ⭐⭐⭐ (운영 본질) |
| 개인화 + 권한 layer (RBAC + ABAC + ACL) | ⭐⭐⭐ (사내 챗봇 본질) |
| 외부 시스템 tool (HR/근태/메일/일정) | ⭐⭐ (개인화 답습) |
| OCR (스캔 PDF) | ⭐ |
| 문서 변경 incremental re-index (W6-3 부채 답습) | ⭐⭐ |
| 답변 평가 (사용자 thumbs up/down) | ⭐⭐ |
| MCP (Model Context Protocol) — 외부 시스템 5+ 통합 시 | ⭐ (운영 후 검토) |
| 다국어 (영어/일본어 답변) | ⭐ |
| 검색 결과 별 페이지 (citation 안 박힌 chunk 더 보기) | ⭐ |

---

## § 13 평가 metric

| metric | 의미 |
|---|---|
| chunk extraction 정확도 | sample .md × heading 단위 chunk 박힘 정확도 |
| 검색 정확도 | corpus query × expected chunk 매칭률 (R@10) |
| LLM 답변 정확도 | 사용자 query × 정답 chunk → 답변 본문 일치율 (manual sample) |
| citation 정확도 | 답변 안 박힌 citation N = 실 chunk N 매칭 |
| TTFB/TTFC/TTFT | 본 프로젝트 W16 UI 측정 답습 |
| corpus 크기 vs 검색 시간 | 인덱싱 N 문서 × 검색 latency |

---

## § 14 외부 자산 / 참조

- **upstream** = `whytul/ai-helper` (산출물 platform 본질)
- **본 프로젝트 자산** = W6 RAG / W7 Agentic / D9 ask / D11 SSE / W16 UI / OTel + 보안
- **본 프로젝트 design 답습** = `docs/eval/` (제거 대상 — upstream 박힘 보존)
- **CBD 가이드** = 본 fork 박힘 X (산출물 platform 본질 — upstream 박힘)

---

## § 15 다음 매듭

본 매듭 종료 후:

| 매듭 | 시점 |
|---|---|
| **cleanup 구현** (~1주) | 별 세션 진입 |
| 1차 sample corpus + 검증 | cleanup 박힌 후 |
| README + fork 안내 | cleanup 박힌 후 |
| deploy + 운영 검증 | 운영 진입 |
| Phase 2 부채 매듭 | 운영 안정 후 |

**다음 세션 진입 시점** = 본 design 박힌 후. 사용자 결정 (cleanup 즉시 / 별 시점 / 보류).
