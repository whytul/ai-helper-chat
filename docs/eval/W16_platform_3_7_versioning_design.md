# W16 § 3.7 D86 — 산출물 버전 관리 1차 design

작성: 2026-05-24
상태: D160~D167 박음 (8 axis). 구현 1차 진입 전 design.
관련: `W16_ui_platform_design.md` § 3.7 reservation → 1차 design (본 문서). § 3.2 (D119~D123) / § 3.4 (D124~D127) / § 3.3 (D128~D135) / § 3.5 (D136~D143) / § 3.6 (D144~D151) / 별 매듭 W_functional_scope (D152~D159) 위에 박힘.

본 문서 = platform 골격 § 3.7 의 sub-feature 1차 design. **6번째 매듭** (7 sub-section 중 6/7). 남은 매듭: § 3.1 8 endpoint view UI 통합 (마지막).

---

## § 0 Self-check (rule)

1. **본질 axis** — 산출물 버전 관리. archive + diff + 재현 + cleanup. 가이드 W16 3 axis 중 1 (D86). 검수자 *재검수 흐름* + 외부 *감사 추적성* + *regression detection* 본질.
2. **미커버 axis** — 변환 자체 (§ 3.2), 양식 (§ 3.3), 메타 (§ 3.4), 묶음 (§ 3.5), 검수 chip (§ 3.6), 기능별 scope (별 매듭), endpoint view UI 통합 (§ 3.1 다음), W6-3 vector DB 정합성·ID 명명 규칙 (별 manifest 매듭 부채).
3. **사용자 가치 단계** — *재검수 + 감사 추적성*. v0 검수 → 정정 → v1 → 검수자 *변경된 부분만* 재검수 (전체 재검수 회피). 외부 감사 (정부 SI / 회계) 친화. SI 운영 환경 본질 axis.
4. **기술 데모 매듭 아님** — 본질 매듭. § 3.5/§ 3.6 위에 박힘 (run_id + confidence_summary 활용). 산출물 platform 매듭 핵심 마무리.

---

## § 1 본질 / 배경

### 1.1 reservation → 1차 design

`W16_ui_platform_design.md` § 3.7 에 reservation 박혔던 3 axis (버전 명명 규칙 / archive 위치 abstraction / diff 가시화 위치) 가 매듭 진입 후 **8 axis 로 확장**:

| reservation (골격) | 1차 design (본 매듭) |
|---|---|
| 버전 명명 규칙 | D161 — incremental `r0042` + git_sha 보조 박음 |
| archive 위치 abstraction | D160 — filesystem 1차 + `ArchiveStore` abstract class |
| diff 가시화 위치 | D163 — UI inline split view 박음 |
| (reservation 없음) | D162 — 재현 snapshot scope (manifest.json) |
| (reservation 없음) | D164 — manifest 자산 통합 전략 (별 sub-매듭 reference) |
| (reservation 없음) | D165 — 저장 quota / cleanup 정책 |
| (reservation 없음) | D166 — 산출물 vs 묶음 버전 단위 (묶음=1 버전) |
| (reservation 없음) | D167 — Phase 2 artifacts / artifact_evaluations 테이블 reservation |

§ 3.3/§ 3.5/§ 3.6 패턴 답습 — reservation 초과는 정상 (매듭 진입 후 본질 발견).

### 1.2 버전 관리의 본질

산출물 파일이 *시간에 따라 변경* 되는 상황 — 검수자가 다음을 알아야 함:

- **무엇이 변경됐나** — diff (이전 vs 현재)
- **언제 누가 변경했나** — version meta (timestamp + git_sha + author)
- **재현 가능한가** — input source + config snapshot
- **추적 가능한가** — 외부 감사 친화 (정부 SI / 회계 표준)
- **regression 없는가** — 정형 truth 손실 없는지

본 매듭 = *시간축* 추적성. § 3.6 chip = *내부* 신뢰성. 서로 직교.

### 1.3 input 자산 — manifest 패턴 4 자산 묶음

본 매듭이 활용하는 자산:

| 자산 출처 | 데이터 |
|---|---|
| § 3.5 묶음 (`7ef9e5e`) | `run_id` (UUID4) + filesystem `exports_tmp/{run_id}/` |
| § 3.6 검수 (`52c1273`) | `confidence_summary` (HIGH/MED/LOW count) + `llm_fallback_used` |
| 별 매듭 W_functional_scope (`7d21cb1`) | `scope=full\|functional` + `target_method_fq_id` + `scope_depth` |
| W6-3 부채 (memory) + ID 명명 규칙 부채 (memory) | `id_manifest_ref` (별 sub-매듭 design 박힘) |

→ 본 매듭 archive layer = 4 자산을 *manifest.json 1 파일* 안 박음 (재현 snapshot 풀세트).

### 1.4 8 axis 컨펌 (2026-05-24)

| axis | 결정 | D# |
|---|---|---|
| 1 — archive 위치 abstraction | (A) filesystem 1차 + `ArchiveStore` abstract class (S3·MinIO 미래 stub) | D160 |
| 2 — 버전 명명 규칙 | (A) incremental `r0042` + git_sha 보조 | D161 |
| 3 — 재현 snapshot scope | (A) 풀세트 통합 manifest.json (run_id+scope+config+input_sources+id_manifest_ref+confidence_summary) | D162 |
| 4 — diff 가시화 위치 | (A) UI inline split view (좌·우 비교) + Phase 2 unified terminal | D163 |
| 5 — manifest 자산 통합 전략 | (A) 별 sub-매듭 `W_manifest_consistency_design.md` 박음 (W6-3 + ID 명명 + 본 매듭 archive 3 부채 묶음) | D164 |
| 6 — 저장 quota / cleanup | (A) 버전 보존 정책 (정책만 박음) + Phase 2 자동 cleanup cron | D165 |
| 7 — 산출물 vs 묶음 버전 단위 | (A) 묶음 → 1 버전 (run_id 단위) — § 3.5 답습 | D166 |
| 8 — Phase 2 DB 영속화 | reservation 만 박음 (artifacts + artifact_evaluations 테이블 schema sketch) | D167 |

mock html 시각화 박힘 = `W16_platform_3_7_versioning_overview_mock.html` (axis 6개 시각화 + reservation 8 슬롯 표시).

---

## § 2 D160 — archive 위치 abstraction

**박힘**: (A) filesystem 1차 + `ArchiveStore` abstract class.

### 2.1 옵션 비교

| 옵션 | 위치 | 망분리 | 1차 채택 |
|---|---|---|---|
| (A) **filesystem 1차** + `ArchiveStore` abstract | local fs `artifacts/` | ✓ | ✅ |
| (B) S3·MinIO 직접 박음 | cloud / self-hosted MinIO | △ (사내 MinIO 박힌 후 OK) | ❌ Phase 2 |
| (C) DB (Postgres bytea) 박음 | PG | ✓ | ❌ (큰 파일 부적합) |
| (D) git LFS | git repo 박음 | ✓ | ❌ (산출물 = derived, git 부적합) |

### 2.2 ArchiveStore abstract class spec

```python
# ai_helper_ai/services/archive_store.py
from abc import ABC, abstractmethod
from pathlib import Path

class ArchiveStore(ABC):
    """archive backend abstraction — filesystem 1차, S3·MinIO Phase 2."""

    @abstractmethod
    def put(self, key: str, content: bytes) -> str:
        """Store and return canonical reference (path or URL)."""

    @abstractmethod
    def get(self, key: str) -> bytes:
        """Retrieve by key."""

    @abstractmethod
    def list(self, prefix: str) -> list[str]:
        """List keys under prefix (for version enumeration)."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        ...

    @abstractmethod
    def delete(self, key: str) -> None:
        """For cleanup (D165)."""


class FilesystemArchiveStore(ArchiveStore):
    def __init__(self, root: Path):
        self.root = root

    def put(self, key: str, content: bytes) -> str:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return str(path)
    ...


# Phase 2 — S3 implementation reservation
class S3ArchiveStore(ArchiveStore):
    """미구현 — Phase 2 운영 진입 시 박힘."""
    pass
```

### 2.3 directory 구조

```
artifacts/                          # ArchiveStore root
└── {project_id}/                   # 예: petclinic-demo
    ├── {endpoint}/                 # erd / table / crud / sequence / component / api / test / impact
    │   ├── {version}/              # 예: r0042
    │   │   ├── {run_id}.{ext}      # 예: f47ac10b.docx
    │   │   ├── {run_id}.manifest.json  # 재현 snapshot
    │   │   └── ... (multiple format — § 3.5 D138 Phase 2 multi-format 시)
```

`run_id` 가 파일명 + manifest 키 일관 — § 3.5 답습.

---

## § 3 D161 — 버전 명명 규칙 (incremental + git_sha)

**박힘**: (A) incremental `r0042` + git_sha 보조.

### 3.1 옵션 비교 (mock 박힘 — axis 2 tab)

| 옵션 | 예시 | 자동화 | 의미 표현 | 1차 채택 |
|---|---|---|---|---|
| (a) semver | `v0.1.0` `v1.0.0` | 수동 | 작성자 의도 박힘 (MAJOR/MINOR/PATCH) | ❌ — 작성자 박음 결정 부담 |
| (b) timestamp | `2026-05-24-14-32` | 100% 자동 | 박힌 시각만 | △ — 의미 X + 긴 문자열 |
| (c) **incremental `r0042`** | `r0001` `r0042` | 100% 자동 | 박힌 순서 | ✅ |

### 3.2 incremental 박힌 이유

- **자동화 100%** — 작성자 박음 0
- **짧고 깔끔** — `r0042` 4 chars (semver `v0.1.0` 7 chars, timestamp 16 chars)
- **manifest 자산 자연 일관** — W6-3 / ID 명명 부채 manifest 의 `auto-generated seq` 패턴과 정확 일관
- **sort 자연** — 4 digit padding, lexicographic 순서 = 실 순서

### 3.3 version seq lookup

```python
# manifest 자산 — version seq 박힘
class VersionManifest(BaseModel):
    project_id: str
    endpoint: str
    last_version: int = 0  # incremental seq
    versions: dict[str, str] = {}  # "r0042" → run_id (역 매핑)

def get_next_version(store: ArchiveStore, project_id: str, endpoint: str) -> str:
    manifest_key = f"{project_id}/{endpoint}/_version_manifest.json"
    if store.exists(manifest_key):
        manifest = VersionManifest.parse_raw(store.get(manifest_key))
    else:
        manifest = VersionManifest(project_id=project_id, endpoint=endpoint)
    manifest.last_version += 1
    version = f"r{manifest.last_version:04d}"
    return version, manifest
```

### 3.4 git_sha 보조

- `version` = primary identifier (`r0042`)
- `git_sha` = 보조 metadata (manifest.json + footer)
- 같은 git_sha = 같은 코드 상태 = 다른 version 박힐 수 있음 (예: scope 만 다름)

### 3.5 Phase 2 — branch 단위 버전

운영 진입 시 = 산출물 *branch* (예: 검수자 review 박힌 후 별 branch) 박힐 가능성. semver 답습 가능 (`v0.1.0-review-jin` 등). 1차 = main branch only.

---

## § 4 D162 — 재현 snapshot scope (풀세트 manifest.json)

**박힘**: (A) 풀세트 통합 manifest.json — 1 JSON = 1 산출물 완전 재현.

### 4.1 manifest.json schema

```python
class ArtifactManifest(BaseModel):
    # === identification ===
    run_id: str  # § 3.5 UUID4
    project_id: str
    endpoint: Literal["api_spec", "erd", "table", "crud_matrix",
                       "sequence", "component", "test_gen", "impact"]
    version: str  # r0042
    format: str  # md/docx/xlsx/ppt

    # === temporal ===
    generated_at: datetime
    git_sha: str

    # === scope (별 매듭 input) ===
    scope: ScopeMetadata  # mode=full|functional, target_method, depth

    # === config (재현 input) ===
    config: ConfigSnapshot  # model, num_ctx, corpus_name, embedding_model

    # === input sources (재현 input) ===
    input_sources: list[InputSourceRef]  # [{path, git_sha}, ...]

    # === § 3.6 검수 메타 ===
    confidence_summary: ConfidenceSummary  # high/med/low count
    llm_fallback_used: bool

    # === manifest 자산 reference (D164 별 sub-매듭) ===
    id_manifest_ref: str  # 예: "manifests/id_naming.b9e3d7c.json"
    vector_db_manifest_ref: str | None = None  # W6-3 부채

    # === 검수자 추적성 ===
    created_by: str  # X-User-Id


class ScopeMetadata(BaseModel):
    mode: Literal["full", "functional"]
    target_method: str | None = None
    depth: int | None = None


class ConfigSnapshot(BaseModel):
    model: str  # 예: gemma4:e4b
    num_ctx: int
    corpus_name: str
    embedding_model: str  # 예: bge-m3


class InputSourceRef(BaseModel):
    path: str  # 예: src/main/java/com/user/UserController.java
    git_sha: str  # commit sha 박힌 시점
```

### 4.2 1 JSON = 완전 재현

manifest.json 가지고 다음 박을 수 있어야:
- 같은 input source files (path + git_sha) 박힘 → 정형 분석 결과 동일
- 같은 config (model + num_ctx + corpus_name) → LLM 호출 결과 비슷
- 같은 scope (mode + target_method + depth) → 같은 entity/method set
- 같은 id_manifest_ref → 같은 ID 매핑
- → **재현 가능**

### 4.3 mock html 의 manifest sample 박힘

axis 4 mock = manifest.json view 시각화 (실 sample).

---

## § 5 D163 — diff 가시화 위치 (UI inline split view)

**박힘**: (A) UI inline split view + Phase 2 unified terminal.

### 5.1 옵션 비교

| 옵션 | UI | 사용자 친화 | 1차 채택 |
|---|---|---|---|
| (A) **UI inline split view** | archive 페이지 안 좌·우 split | 검수자 친화 ★★★ | ✅ |
| (B) 별 페이지 | 별 URL `/archive/{project_id}/{endpoint}/diff` | 페이지 navigation 부담 | ❌ |
| (C) unified terminal diff | `git diff` 스타일 텍스트 | 개발자 친화 | △ Phase 2 |

### 5.2 split view spec

mock html axis 3 박힌 형식:

```
[ archive 페이지 ]
┌─────────────────┬────────────────────────────────────────────┐
│ 버전 list       │ diff view                                   │
│ (sidebar)       │                                             │
│                 │ ┌─────────────┬─────────────┐               │
│ ▶ r0042 (cur)   │ │ r0041 (left)│ r0042 (right)│               │
│   r0041         │ │             │             │               │
│   r0040         │ │ ## Entity   │ ## Entity   │               │
│   r0039         │ │             │             │               │
│   ...           │ │ ### Order   │ ### Order   │               │
│                 │ │ - 주문 정보 │ + 주문 정보 │ ← 변경         │
│                 │ │             │   + 결제 분할 │ ← 추가         │
│                 │ └─────────────┴─────────────┘               │
└─────────────────┴────────────────────────────────────────────┘
```

### 5.3 diff 알고리즘

- markdown text-diff (line 단위) — `difflib.ndiff` 또는 `unified_diff` 답습
- W12/W15 markdown 보존 자산 활용 (생성된 .md 그대로 비교)
- format 별 분기:
  - `.md` = 직접 text-diff (정확)
  - `.docx` = python-docx text extract → text-diff (정확도 약함, table cell + paragraph 만)
  - `.xlsx` = cell 단위 diff (sheet × row × col)
  - `.ppt` = slide text extract → text-diff

1차 = **`.md` 만 지원** (정확도 ★★★). 다른 format = Phase 2.

### 5.4 backend endpoint

```
GET /api/archive/{project_id}/{endpoint}/versions
  → 버전 list (sidebar)

GET /api/archive/{project_id}/{endpoint}/{version}/manifest
  → 단일 manifest.json

GET /api/archive/{project_id}/{endpoint}/diff?from={v1}&to={v2}
  → unified diff (markdown text) — 1차 .md only
```

### 5.5 UI 측 spec (React)

```tsx
function ArchiveDiffPage({ projectId, endpoint }) {
  const versions = useArchiveVersions(projectId, endpoint);
  const [fromVer, setFromVer] = useState(versions[1]);  // 이전
  const [toVer, setToVer] = useState(versions[0]);      // 현재
  const diff = useDiff(projectId, endpoint, fromVer, toVer);

  return (
    <Layout>
      <VersionSidebar versions={versions} current={toVer} onSelect={setToVer} />
      <SplitDiffView fromVer={fromVer} toVer={toVer} diff={diff} />
    </Layout>
  );
}
```

`SplitDiffView` = 좌·우 column + 빨강 removed / 초록 added 강조 (CSS + diff parser).

### 5.6 Phase 2 — unified terminal diff

개발자 친화 — CLI/CI 에서 `ai-helper diff erd r0041 r0042` 박는 흐름. 1차 미박음.

---

## § 6 D164 — manifest 자산 통합 전략 (별 sub-매듭)

**박힘**: (A) 별 sub-매듭 `W_manifest_consistency_design.md` 박음.

### 6.1 3 부채 묶음 본질

| 부채 | manifest 본질 |
|---|---|
| W6-3 vector DB 정합성 (memory § 4) | chunk 자연 키 ↔ point_id 매핑 (Qdrant) |
| ID 명명 규칙 (memory § 4) | 컴포넌트 자연 키 ↔ 산출물 ID 매핑 |
| **본 매듭 archive** (D162) | run_id ↔ version + scope + input sources + id_manifest_ref |

→ 3 부채 = 같은 alg (자연 키 → manifest lookup + auto-generate). 별 매듭 design 가치 ↑.

### 6.2 별 sub-매듭 design 박을 axis (reservation)

`W_manifest_consistency_design.md` 안 박을 axis:

1. **manifest 위치 통합** — filesystem (`docs/ai-helper/manifests/`) / DB / git repo 안
2. **자연 키 → seq 박힘 alg** — uuid5 / hash / 단순 incremental
3. **충돌 처리** — user wins / auto wins / error
4. **legacy import** — Excel/CSV → manifest 박힘
5. **manifest cross-reference** — vector DB manifest ↔ id manifest ↔ archive manifest 연결
6. **versioning of manifests** — manifest 자체도 버전 박힘? (recursion?)
7. **diff propagation** — manifest 변경 시 영향 산출물 detect
8. **CI/CD hook** — git push → manifest auto-update

→ **별 매듭 design 진입 시점** = 운영 진입 직전 일괄 (§ 3.7 + § 3.1 platform 매듭 마무리 후).

### 6.3 본 매듭에서 박힘

본 매듭은 *reference 만*:
- `ArtifactManifest.id_manifest_ref: str` — 별 매듭 design 박힌 후 정확한 path 박힘
- `ArtifactManifest.vector_db_manifest_ref: str | None` — W6-3 박힌 후 박힘 (현재 None)

본 매듭 1차 박힘 = 본 매듭 자체 archive manifest 만 박음 (`{run_id}.manifest.json`). 3 매듭 통합 = Phase 2.

---

## § 7 D165 — 저장 quota / cleanup 정책

**박힘**: (A) 버전 보존 정책 박음 + Phase 2 자동 cleanup cron.

### 7.1 1차 보존 정책 (정책만 박음, 실행 미박음)

- **MAJOR 버전** (semver 박힌 환경 시) = 무한 보존
- **MINOR 버전** = 최근 N개 (default N=10)
- **PATCH 버전** = 최근 M개 (default M=5)
- **incremental 버전** (본 매듭 D161 박힘) = 최근 K개 (default K=20)

→ 1차 incremental 박힘 = 최근 20 버전 보존 + 21+ 버전 = cleanup 대상.

### 7.2 자동 cleanup cron (Phase 2)

```python
# ai_helper_ai/services/archive_cleanup.py — Phase 2 미구현
async def cleanup_old_versions(store: ArchiveStore, project_id: str, endpoint: str):
    versions = sorted(store.list(f"{project_id}/{endpoint}/"))
    keep = versions[-20:]  # 최근 20
    for v in versions:
        if v not in keep:
            store.delete(v)
```

본 매듭 = 정책 박음만. 자동 cleanup 실행 = Phase 2 (운영 corpus 진입 + storage 부담 측정 후).

### 7.3 사용자 보존 토글

운영 진입 후 사용자 박을 수 있도록:
- archive UI 안 = "이 버전 영구 보존" toggle (cleanup cron 회피)
- 정책 + manual override 박힘

→ Phase 2 부채.

### 7.4 storage 추정

본 프로젝트 PetClinic 환경 = `.docx` 평균 ~50KB × 20 버전 × 8 endpoint × 4 format = ~32MB / project. 운영 SI 환경 = 10x ~ 100x.

→ 1차 = storage 부담 작음. cleanup 박힘 = 운영 측정 후.

---

## § 8 D166 — 산출물 vs 묶음 버전 단위

**박힘**: (A) 묶음 → 1 버전 (run_id 단위).

### 8.1 옵션 비교

| 옵션 | 단위 | 본질 |
|---|---|---|
| (A) **묶음 → 1 버전** (run_id 단위) | 1 묶음 호출 = 1 archive set (N endpoint × M format) | § 3.5 D141 답습 |
| (B) 산출물 → 1 버전 | 1 endpoint 단위 (묶음 안 endpoint 마다 별 version) | 산출물 별 진화 추적 ↑ |

### 8.2 (A) 박힌 이유

- **§ 3.5 묶음 매듭 답습** — D136 (개별만 1차) + D141 (run_id) 일관
- **검수자 흐름 자연** — "이 묶음 결과" 단위 검수, 묶음 안 endpoint 별 각자 보존 부자연
- **manifest 일관** — 1 run_id = 1 manifest = 1 버전

### 8.3 endpoint 별 버전 추적

(B) endpoint 별 버전 추적 = (A) 묶음 박힌 후 *endpoint 별 history 조회* layer 박음:

```python
# 같은 endpoint 의 모든 버전 추적 (묶음 단위 무관)
GET /api/archive/{project_id}/erd/history
  → [r0042, r0041, r0040, ...] (erd 만 박힌 버전 list)

# 각 버전 = 묶음 호출의 일부
```

→ (A) + history layer 둘 다 박힘 = 본질 만족.

### 8.4 묶음 일부 실패 케이스 (§ 3.5 D140 best-effort)

§ 3.5 D140 박힘 = best-effort (1 endpoint 실패 = skip + 다음 계속).

→ 묶음 1 버전 안 *성공 endpoint 만* archive 박힘. 실패 endpoint = manifest 안 `failed_endpoints` 박힘 (재현 시 인지).

```python
class ArtifactManifest(BaseModel):
    ...
    # § 3.5 D140 best-effort 결과
    success_endpoints: list[str]  # 박힌 endpoint list
    failed_endpoints: list[FailedEndpointRef]  # endpoint_id + error_code + error_summary
```

---

## § 9 D167 — Phase 2 artifacts / artifact_evaluations 테이블

**박힘**: reservation 만 박음 (1차 filesystem-only). schema sketch 박음 = Phase 2 마이그레이션 입력.

### 9.1 1차 vs Phase 2 책임 경계

| 영역 | 1차 (본 매듭) | Phase 2 |
|---|---|---|
| archive 저장 | filesystem | DB (`artifacts.file_path`) + filesystem (실 파일) |
| manifest 저장 | filesystem JSON | DB (`artifacts.manifest_json`) |
| version lookup | filesystem (`_version_manifest.json`) | DB SELECT |
| diff 가시화 | filesystem markdown 박힘 | DB 또는 filesystem |
| 검수 actions (코멘트/승인) | 미박음 (§ 3.6 D151 read-only) | DB (`artifact_evaluations`) |

### 9.2 artifacts 테이블 schema (mock html axis 5 박힘)

```sql
CREATE TABLE artifacts (
    id              BIGINT PRIMARY KEY,
    project_id      VARCHAR(64) NOT NULL,
    endpoint        VARCHAR(32) NOT NULL,
    version         VARCHAR(32) NOT NULL,
    run_id          UUID UNIQUE NOT NULL,
    file_path       VARCHAR(512),  -- filesystem or S3 key
    format          VARCHAR(8),    -- md/docx/xlsx/ppt
    git_sha         VARCHAR(40),
    scope_mode      VARCHAR(16),   -- full/functional
    target_method   VARCHAR(256),  -- nullable
    confidence_high INTEGER,
    confidence_med  INTEGER,
    confidence_low  INTEGER,
    llm_fallback_used BOOLEAN,
    manifest_json   JSONB,         -- ArtifactManifest 풀세트
    created_at      TIMESTAMP,
    created_by      VARCHAR(64),

    INDEX idx_artifacts_lookup (project_id, endpoint, version),
    INDEX idx_artifacts_run (run_id)
);
```

### 9.3 artifact_evaluations 테이블 schema (mock html axis 6 박힘)

```sql
CREATE TABLE artifact_evaluations (
    id              BIGINT PRIMARY KEY,
    artifact_id     BIGINT NOT NULL,  -- FK
    reviewer        VARCHAR(64) NOT NULL,
    section_path    VARCHAR(256),     -- 예: "3. Entity 상세 > User"
    verdict         VARCHAR(16),      -- approved/rejected/needs_revision
    comment         TEXT,             -- § 3.6 Phase 2 action
    confidence_override VARCHAR(8),   -- high/med/low (검수자 정정)
    created_at      TIMESTAMP,

    FOREIGN KEY (artifact_id) REFERENCES artifacts(id)
);
```

### 9.4 Phase 2 진입 trigger

- 운영 진입 직전 (Phase 7) — DB 인프라 박힌 후
- 검수 actions 본격 도입 시 (§ 3.6 D151 Phase 2)
- archive query 빈도 측정 시 (filesystem grep 부담 ↑ 박힌 후)

### 9.5 1차 → Phase 2 마이그레이션 path

filesystem `{run_id}.manifest.json` → DB row 1:1 매핑 자연:
- `file_path` = filesystem 경로
- `manifest_json` = manifest.json 통째 박힘
- 다른 컬럼 = manifest 안에서 추출 (denormalized for query)

migration = `INSERT INTO artifacts SELECT ... FROM filesystem walk` 한번 실행.

---

## § 10 schema + URL spec 종합

### 10.1 schema (ai-service)

```python
# ai_helper_ai/schemas/archive.py
class ScopeMetadata(BaseModel):
    mode: Literal["full", "functional"]
    target_method: str | None = None
    depth: int | None = None

class ConfigSnapshot(BaseModel):
    model: str
    num_ctx: int
    corpus_name: str
    embedding_model: str

class InputSourceRef(BaseModel):
    path: str
    git_sha: str

class FailedEndpointRef(BaseModel):
    endpoint_id: str
    error_code: str
    error_summary: str

class ConfidenceSummary(BaseModel):  # § 3.5/§ 3.6 일관
    high: int = 0
    medium: int = 0
    low: int = 0

class ArtifactManifest(BaseModel):
    run_id: str
    project_id: str
    endpoint: str
    version: str  # r0042
    format: str
    generated_at: datetime
    git_sha: str
    scope: ScopeMetadata
    config: ConfigSnapshot
    input_sources: list[InputSourceRef]
    confidence_summary: ConfidenceSummary
    llm_fallback_used: bool
    success_endpoints: list[str] = []  # 묶음 케이스 (§ 3.5 D140)
    failed_endpoints: list[FailedEndpointRef] = []
    id_manifest_ref: str
    vector_db_manifest_ref: str | None = None
    created_by: str


class VersionManifest(BaseModel):
    """endpoint 별 version seq 박힘 — incremental seq."""
    project_id: str
    endpoint: str
    last_version: int = 0
    versions: dict[str, str] = {}  # "r0042" → run_id
```

### 10.2 URL spec

```
GET  /api/archive/{project_id}/{endpoint}/versions
  → 버전 list (sidebar)

GET  /api/archive/{project_id}/{endpoint}/{version}
  → 단일 manifest.json + 파일 list

GET  /api/archive/{project_id}/{endpoint}/{version}/file/{filename}
  → 산출물 파일 다운로드

GET  /api/archive/{project_id}/{endpoint}/diff?from={v1}&to={v2}
  → unified diff (markdown text) — 1차 .md only

POST /api/archive/{project_id}/{endpoint}/preserve  (Phase 2)
  → 영구 보존 toggle (cleanup 회피)
```

### 10.3 § 3.5 묶음 매듭 통합 흐름

```python
# § 3.5 bundle_service.py 안 archive layer 호출
async def stream_bundle(req):
    yield metadata_event(...)
    version, version_mf = get_next_version(store, req.project_id, "bundle")
    # 또는 endpoint 별로 version 박음 (D166 (A) — 묶음 단위지만 endpoint 별 archive 박힘)

    for idx, ep in enumerate(req.endpoints, start=1):
        yield endpoint_started_event(ep, idx, total)
        try:
            result = await run_one_endpoint(ep)
            # § 3.7 archive layer
            archive_key = f"{req.project_id}/{ep.id}/{version}/{run_id}.{ep.format}"
            store.put(archive_key, result.file_content)
            manifest = build_manifest(req, ep, result, version, run_id)
            manifest_key = f"{req.project_id}/{ep.id}/{version}/{run_id}.manifest.json"
            store.put(manifest_key, manifest.json().encode())
            yield endpoint_completed_event(ep, file_url=archive_key, ...)
        except ...:
            yield endpoint_failed_event(ep, ...)
    yield all_completed_event(...)
```

---

## § 11 구현 분량 예상

| 모듈 | 신규/수정 | 분량 |
|---|---|---|
| ai-service `services/archive_store.py` — `ArchiveStore` abstract + `FilesystemArchiveStore` | 신규 ~150 | 150 |
| ai-service `services/version_manager.py` — `get_next_version` + `VersionManifest` 박힘 | 신규 ~80 | 80 |
| ai-service `services/manifest_builder.py` — `build_manifest(req, ep, result, ...)` | 신규 ~120 | 120 |
| ai-service `services/diff_service.py` — markdown text-diff | 신규 ~80 | 80 |
| ai-service `routers/archive.py` — 4 GET endpoint | 신규 ~80 | 80 |
| ai-service `schemas/archive.py` — schema 풀세트 | 신규 ~100 | 100 |
| ai-service `services/bundle_service.py` 확장 — archive layer 호출 (§ 3.5) | 수정 ~30 | 30 |
| 단위 테스트 (archive_store / version_manager / manifest_builder / diff_service / endpoint 흐름) | 신규 ~200 | 200 |
| e2e 테스트 (1 endpoint sample → archive 박힘 → 버전 list → diff) | 신규 ~80 | 80 |
| UI `pages/ArchivePage.tsx` — 버전 list sidebar + SplitDiffView | 신규 ~250 | 250 |
| UI `components/SplitDiffView.tsx` — diff 렌더 (좌·우 column + 강조) | 신규 ~120 | 120 |
| UI `lib/api/archive.ts` — 4 endpoint client | 신규 ~50 | 50 |
| UI 측 회귀 | 신규 ~80 | 80 |
| **합계** | | **~1340 줄** |

§ 3.5 (~1070) / § 3.6 (~1090) 와 비슷한 분량. UI 측 (~500) > ai-service (~640) — split view UI 본질.

---

## § 12 Phase 2 부채

| 부채 | 출처 | 우선순위 |
|---|---|---|
| S3·MinIO `ArchiveStore` 구현 | axis 1 D160 | ⭐⭐ (운영 storage 부담 ↑ 시) |
| `artifacts` 테이블 DB 영속화 + 마이그레이션 | axis 8 D167 | ⭐⭐ (운영 진입 직전 + 검수 actions 박힌 후) |
| `artifact_evaluations` 테이블 + § 3.6 D151 (B)/(C) 코멘트/승인 흐름 | axis 8 D167 | ⭐⭐ (검수 운영 단계) |
| 자동 cleanup cron + 보존 정책 적용 | axis 6 D165 | ⭐ (storage 부담 측정 후) |
| 사용자 영구 보존 toggle UI | axis 6 D165 | ⭐ (cleanup 박힌 후) |
| `.docx`/`.xlsx`/`.ppt` diff (1차 .md only) | axis 4 D163 | ⭐⭐ (운영 format 다양화 시) |
| unified terminal diff (CLI) | axis 4 D163 | ⭐ (개발자 친화) |
| branch 단위 버전 (semver `v0.1.0-review-jin` 등) | axis 2 D161 | ⭐ (검수자 review 박힌 후 별 branch 가치 ↑) |
| `W_manifest_consistency_design.md` 별 매듭 design | axis 5 D164 + W6-3 부채 + ID 명명 부채 | ⭐⭐⭐ (3 부채 묶음 매듭 — § 3.7 + § 3.1 박힌 후) |
| endpoint 별 history 조회 layer | axis 7 D166 | ⭐ (운영 진입 후 query 패턴 확립) |
| diff 안 chip 변화 시각화 (HIGH → MED 등 confidence 변화 강조) | § 3.6 + § 3.7 묶음 | ⭐⭐ (검수 가치 ↑) |
| regression alert (정형 truth 손실 detect) | axis 4 D163 | ⭐ (자동 검수 — 운영 측정 후) |

---

## § 13 평가 metric

| metric | 의미 | 측정 |
|---|---|---|
| archive put/get latency | filesystem write/read time | 단위 테스트 (sample sample × 100) |
| version seq 충돌 빈도 | concurrent run 시 same version 박힘 | concurrent test (asyncio.gather × 5) |
| manifest.json size | manifest 크기 (input_sources 박힘 영향) | sample 측정 — 운영 corpus 진입 시 |
| diff time | markdown sample × 2 → diff render | UI 측 (`SplitDiffView` benchmark) |
| storage growth | project × 시간 × 버전 = 누적 size | 운영 측정 (Phase 7) |
| 검수 재검수 TTC | v0 검수 → 정정 → v1 → 재검수 까지 시간 | manual sample (검수자 1명 × 시나리오 3) |
| diff 발견율 | 새 버전에서 *실제 정형 truth 손실* 발견 → diff 의 빨강 marker 매칭률 | regression test |

---

## § 14 외부 자산 / 참조

- **§ 3.2 Export** (`b437808`, D119~D123) — Export 파일 생성 layer (본 매듭은 archive 만)
- **§ 3.3 양식** (`92e5696`, D128~D135) — NIA head + base.docx (산출물 본질)
- **§ 3.4 메타** (`2cbfcbf`, D124~D127) — 표지 메타 / footer (`git_sha`/`version`/`timestamp`)
- **§ 3.5 묶음** (`7ef9e5e`, D136~D143) — **`run_id` (UUID4) + `confidence_summary` event** — 본 매듭 input
- **§ 3.6 검수 UX** (`52c1273`, D144~D151) — `confidence_summary` + sentinel marker (본 매듭 manifest 박힘)
- **별 매듭 W_functional_scope** (`7d21cb1`, D152~D159) — `scope` 메타 (본 매듭 manifest 박힘)
- **W6-3 부채** (memory § 4) — vector DB manifest (별 sub-매듭 design 박힘)
- **ID 명명 부채** (memory § 4) — 산출물 ID manifest (별 sub-매듭 design 박힘)
- **가이드** `SI_LLM_구축_가이드_1.md` § 6 line 702~712 — `artifact_evaluations` schema base
- **가이드** § 6 line 705 — `artifacts` schema base
- **mock html** `W16_platform_3_7_versioning_overview_mock.html` — 6 axis 시각화 + reservation 8 슬롯

---

## § 15 다음 매듭

본 매듭 종료 후 platform 매듭 진행 — **6/7 sub-section 박힘**. 남은 매듭 1개 (마지막):

| 매듭 | 의존 input | 우선순위 |
|---|---|---|
| § 3.1 8 endpoint view UI 통합 | § 3.2~§ 3.7 모든 매듭 박힌 후 + 별 매듭 W_functional_scope picker + W6-3/ID 명명 manifest 자산 | ⭐⭐⭐ 마지막 |

§ 3.1 = **platform 매듭 마무리** — 8 endpoint × 4 format × scope picker × 검수 chip × archive diff 통합 UI 페이지. ai-helper-ui 의 본격 production-ready 화면.

본 매듭 박힌 후 platform 매듭 = **7/7 완료** (1 매듭만 남음).

**별 sub-매듭** (Phase 2 부채 → manifest 통합 design):
- `W_manifest_consistency_design.md` — W6-3 vector DB manifest + ID 명명 manifest + 본 매듭 archive manifest **3 부채 묶음** 별 design 매듭. 시점 = § 3.1 박힌 후 운영 진입 직전 일괄.
