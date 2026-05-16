# W16 — UI MVP 디자인 결정

작성: 2026-05-17
상태: D11 SSE 종결 후 진입 (UI 가 SSE 즉시 활용 자연)
관련: memory D87 확정 + D117~D123, `ai-helper-ui/` monorepo 신규

## 1. 배경 / 본질 — W16 sub-feature 첫 매듭

가이드 W16 = UI / Spring Security 풀세트 / 산출물 버전 관리. W14/W15 분할 정신 답습 — 1차 매듭 = 가치 명확 + 검증 가능.

**UI 채택 근거** (D11 SSE 자산 활용 자연):
- ask/agent SSE = 사용자 체감 가치 입증의 client UI 필요
- spec/dev 산출물 (markdown + Mermaid) = browser 렌더 필요
- 사용자 검수 흐름 = hallucinated/confidence 시각화 필요

## 2. D87 — React + TypeScript + Vite (확정)

phase7_milestone_results.md §5.2 TBD pending 결정. 사용자 결정 (a) React 채택.

### 분기 분석 (사용자 결정 후)

| | 채택 |
|---|---|
| (a) React + TS + Vite | ✅ 가이드 1순위, SSE/Mermaid ecosystem 풍부 |
| (b) Thymeleaf | ❌ SSE/Mermaid 약, 모던 UX 약 |
| (c) HTMX + Spring | ❌ ecosystem 작음 |
| (d) FastAPI + Jinja2 | ❌ ai-service 책임 폭증 |

## 3. D117 MVP scope — ask SSE + erd Mermaid + sidebar

**결정: 2 핵심 endpoint + layout. 나머지 12 endpoint W16 UI 2차 (별 매듭).**

### 분기 분석

| | scope | 분량 | 가치 |
|---|---|---|---|
| **(A) ask SSE + erd + sidebar** | 2 endpoint | ~800~1200줄 | **SSE + Mermaid 둘 다 입증** |
| (B) ask + 5 spec (Mermaid 전부) | 6 endpoint | ~1500줄 | 산출물 cover ↑ |
| (C) ask + agent SSE + 1 spec | 3 endpoint (SSE 둘 다) | ~1000줄 | SSE 풀세트 |
| (D) 15 endpoint 전체 | 15 | ~2000+ | 본격, 1차 분량 폭증 |

**(A) 채택** — SSE (체감 가치) + Mermaid (시각 가치) 둘 다 입증 + sidebar 로 확장 path 명확.

## 4. D118 project 위치 — monorepo `ai-helper-ui/`

**결정: `ai-helper/ai-helper-ui/` (backend/ai-service 일관).**

### 근거

- 가이드 정신 — backend/ai-service 가 같은 repo (monorepo)
- 배포 lifecycle = 운영 진입 시 동시 진행 (UI 가 ai-service endpoint 호출)
- design 문서 + 결정 큐 일관 추적

### 디렉토리 구조

```
ai-helper/
├─ backend/             # Spring Boot
├─ ai-service/          # FastAPI
├─ ai-helper-ui/        # React (W16 UI 신규)
│  ├─ src/
│  ├─ public/
│  ├─ package.json
│  ├─ vite.config.ts
│  └─ tsconfig.json
├─ docs/
└─ ...
```

## 5. D119 빌드 chain — npm + Vite + ESLint + Prettier + TypeScript strict

**결정: 표준 React + TS + Vite 셋업.**

### 도구

- **npm** (pnpm/yarn 미사용 — 사용자 환경 npm 만 가용)
- **Vite** (빠른 dev server + 표준)
- **ESLint** + **Prettier** (코드 quality)
- **TypeScript strict** (`strict: true`, `noUncheckedIndexedAccess: true`)

### node 버전

- node 25.9.0 (사용자 환경 OK, Vite 5+ 호환)

## 6. D120 컴포넌트 lib — Tailwind CSS + 자체 컴포넌트

**결정: Tailwind utility-first + 자체 컴포넌트. MUI/AntD 미사용.**

### 근거

- 망분리 인프라 단순화 (큰 컴포넌트 lib 미사용)
- 분량 통제 (1차 MVP scope 안)
- Tailwind = utility class, 자체 컴포넌트 ↑

## 7. D121 상태 관리 — useState/useReducer 만

**결정: Redux/Zustand 미사용. 1차 MVP 분량 통제.**

### 근거

- ask SSE / erd 패널 = local state 충분 (form input + SSE event list + Mermaid SVG)
- 상태 관리 lib = 1차 미커버 (Phase 2 — 전체 endpoint 확장 시점)

## 8. D122 SSE client — `@microsoft/fetch-event-source`

**결정: POST + SSE 호환. EventSource native 미사용.**

### 근거

- W3C EventSource API = **GET only**. 우리 SSE endpoint = POST (`?stream=true`)
- `@microsoft/fetch-event-source` = fetch + ReadableStream + 표준 SSE parsing, POST 지원
- 검증된 lib (Microsoft 유지보수)

### 대안

- 자체 구현 (fetch + ReadableStream + 수동 SSE parser) — 분량 ↑, validate 어려움
- GET endpoint 도입 (current SSE 변경) — 본질 위반

## 9. D123 test — manual (1차), Playwright (Phase 2)

**결정: 1차 MVP = manual sanity (브라우저 동작 확인). Playwright e2e Phase 2.**

### 근거

- 1차 분량 통제
- frontend test 인프라 도입 = 별 매듭 (Vitest unit + Playwright e2e)

## 10. 진행 체크리스트 (Task #42~#45)

- [x] Task #42 — design (현재)
- [ ] Task #43 — vite create + dependency install
- [ ] Task #44 — sidebar layout + ask SSE panel + erd Mermaid panel
- [ ] Task #45 — manual sanity + memory + commit + push

### 진입 직전 게이트

- [x] node 25.9.0 / npm 11.12.1 가용
- [x] ai-service / backend / Qdrant / Ollama background 가동 중 (이전 매듭 측정 자원)
- [x] D11 SSE (ask + agent) 완료 — UI 가 호출 대상

## 11. 후속 진입

### W16 UI 2차 (별 매듭)

- 나머지 12 endpoint UI:
  - /api/agent SSE panel (tool_call event 시각화)
  - /api/spec/{api,table,crud-matrix,sequence,component} — Mermaid 또는 표
  - /api/dev/{test-gen,impact} — 코드 highlight + 위험도 표시
  - /api/embed, /api/index, /api/search — 디버깅 도구
  - /api/chat, /api/infer/sql — 보조
- 검수 흐름 풍부화 (confidence/hallucinated 강조)
- Routing (react-router 도입)
- 상태 관리 lib (Zustand 등 도입 검토)

### W16 Spring Security (별 매듭)

- backend `SECURITY_TODO.md` 6 영역 풀세트
- UI 측 로그인/토큰 처리 (Bearer)
- D85 첫 단계 결정

### W16 산출물 버전 관리 (별 매듭)

- backend analysis_runs 확장 (version_id)
- ai-service response 메타 (version)
- UI 측 버전 history view

### Phase 2 부채

- Playwright e2e test 인프라
- 상태 관리 lib (Zustand/Redux Toolkit)
- 컴포넌트 storybook
- i18n (영어 도입 시)
- accessibility (ARIA, 키보드 네비)
- darkmode (Tailwind class 기반)

## 부록 A — 컴포넌트 구조 sketch

```
ai-helper-ui/
└─ src/
   ├─ main.tsx               # React entry
   ├─ App.tsx                # Layout: sidebar + main
   ├─ index.css              # Tailwind base
   ├─ components/
   │  ├─ Sidebar.tsx         # endpoint 선택 (ask / erd / ...)
   │  ├─ AskPanel.tsx        # ask SSE — 입력 form + token streaming + citations
   │  ├─ ErdPanel.tsx        # erd — java_sources 입력 + Mermaid render
   │  ├─ Markdown.tsx        # react-markdown wrapper
   │  └─ Mermaid.tsx         # mermaid.js render
   └─ lib/
      ├─ api.ts              # REST client (fetch wrapper) + SSE client
      └─ types.ts            # endpoint schema types
```

### 핵심 동작

**AskPanel (SSE)**:
1. form 입력 (query, collection, top_k)
2. submit → POST `/api/ask?stream=true` via `fetchEventSource`
3. event 별 state 업데이트:
   - `metadata` → 헤더 표시 (model, request_id)
   - `citations` → 위쪽 카드 (chunks_in_context with footnote)
   - `token` → 본문에 append (token streaming)
   - `done` → metadata footer (llm_calls, hallucinated)
   - `error` → error banner + partial_response 보존
4. ping event 무시 (keepalive)

**ErdPanel (Mermaid)**:
1. form 입력 (java_sources textarea, multi-file)
2. submit → POST `/api/spec/erd`
3. 응답 받음 → markdown body 안 Mermaid 코드 블록 추출 → Mermaid.tsx 가 render
4. 응답 시간 + metadata 표시

### 망분리 배포

```bash
# 빌드
cd ai-helper-ui
npm run build
# → dist/ 폴더에 정적 bundle

# 운영 nginx config
server {
  listen 80;
  root /var/www/ai-helper-ui/dist;
  index index.html;

  # SPA fallback
  location / {
    try_files $uri /index.html;
  }

  # API proxy (CORS 회피)
  location /api/ {
    proxy_pass http://ai-service:8000;
    proxy_buffering off;          # SSE 필수
    proxy_read_timeout 600s;       # 긴 LLM call 대응
  }
}
```
