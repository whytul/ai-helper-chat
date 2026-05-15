# Phase 7 운영 검증 마일스톤 — 사전 설계

작성: 2026-05-15
상태: W16 진입 직전 게이트, 사전 설계 (사후 results 별도 문서)
관련: memory D88~D92, `ai-service/tests/eval/phase7/`, OSS PetClinic corpus

## 1. 배경 / 본질 — Phase 7 진입의 critical input

Phase 1~6 = 코드 산출물 (15 endpoint, ~6000줄). Phase 7 = 운영화 인프라.

**문제**: W16 (UI / Spring Security 풀세트 / 산출물 버전 관리) 의 결정이 운영 측정값 의존:
- LLM 모델 / `num_ctx` 충분성 → Modelfile 결정
- 동시 호출 latency / 한도 → 인프라 sizing
- 캐싱 도입 시점 (D12) → 응답 시간 분포
- Spring Security 우선순위 (D85) → 인증/권한 흐름 위험도
- 산출물 버전 메타 schema (D86) → 사용자 검수 흐름

**측정 없이 W16 진입 = 추측 setup**. Phase 7 직전 일괄 측정 마일스톤 = 결정 input 확보.

### 통합 처리

마일스톤이 누적 부채 통합 처리:
- W12 e2e 실측 (chain_edge_recall)
- W13 e2e 실측 (component_recall)
- W14 e2e 실측 (parse_valid_rate, mockito_setup_correctness)
- W15 e2e 실측 (caller_recall, risk_level_accuracy)
- W11 b3 eval 확장 (운영 corpus)

→ Phase 4/5/6 산출물 모두 한 마일스톤 안에서 측정.

## 2. D88 산출물 분리 — 사전 design + 사후 results

**결정**: W6-2 패턴 답습 (`W6-2_design.md` + `W6-2_reranker_ab.md` 분리).

| 문서 | 시점 | 역할 |
|---|---|---|
| **`phase7_milestone_design.md`** (현재) | 사전 (측정 전) | 임계값 사전 정의, 측정 흐름, 합격 기준 |
| **`phase7_milestone_results.md`** | 사후 (측정 후) | 실 측정 결과, 합격/실패, 후속 결정 입력 |

### Cherry-picking 방지

사전 design 의 임계값을 사후 조정 X. 측정 후 임계값 변경 = 결과 cherry-picking. **실패 시 fail-fast** + 재측정 또는 후속 부채.

## 3. D89 Corpus — OSS Spring PetClinic + 통제 corpus 비교

**결정**: 두 corpus 측정.

| Corpus | 위치 | 역할 |
|---|---|---|
| **통제 corpus** (w7+w9, 10 files) | `ai-service/tests/eval/{w7_corpus,w9_corpus}/` | baseline — 정답 set 명확 |
| **OSS PetClinic** (~50 files) | `ai-service/tests/eval/phase7_corpus/` (clone 후 추출) | 실 project — generalization gap 측정 |

### PetClinic 채택 근거

- Spring Boot + JPA + JDBC + (옵션) MyBatis sample
- @RestController / @Service / @Repository / @Entity 풀세트
- 도메인: Owner / Pet / Visit / Vet — 통제 corpus 와 다른 도메인 (generalization 검증)
- Apache 2.0 license — 사내 사용 OK

### 사내 SI project 부재 시 한계

- regulatory / 사내 컨벤션 코드 미커버 — Phase 2 (사내 진입 후 별 마일스톤)
- 비표준 명명 / 한국어 비즈니스 로직 X — w11 corpus 의 비표준 명명 부채와 같이

## 4. D90 측정 metric + 임계값 사전 정의 (cherry-picking 방지)

### 운영 metric (모든 endpoint 공통)

| Metric | 임계값 (시작값) | 측정 |
|---|---|---|
| 응답 시간 p50 | < 3s | 100 호출 |
| 응답 시간 p95 | < 10s | 동일 |
| 응답 시간 p99 | < 30s | 동일 |
| LLM fallback rate | < 10% | response 메타 누적 |
| 동시 호출 latency 증가율 (10x 동시) | < 2x p50 | asyncio.gather |
| memory peak | < 4GB | psutil 측정 |

### Endpoint 별 정확성 metric

| Endpoint | Metric | 임계값 (시작값) |
|---|---|---|
| W6 search | Recall@10 / nDCG@10 | > 0.85 / > 0.75 |
| W6-2 rerank | ΔRecall@10 | > +0.02 |
| D9 ask | citation_validity / hallucinated_citations | > 0.9 / < 5% |
| W7 agent | multi_hop_recall / stopped_reason completed | > 0.7 / > 80% |
| W8 api spec | endpoint_coverage / description_quality (sample) | > 0.95 / TBD |
| W9 erd | entity_count / relationship_recall | exact / > 0.9 |
| W10 table | column_recall / table_count | > 0.95 / exact |
| W11 crud-matrix | crud_accuracy / matrix_recall_strict | > 0.85 / > 0.75 |
| W12 sequence | chain_edge_recall / chain_edge_precision | > 0.8 / > 0.7 |
| W13 component | component_recall / dependency_edge_recall | > 0.85 / > 0.7 |
| W14 test-gen | parse_valid_rate / mockito_setup_correctness | > 0.8 / > 0.85 |
| W15 impact | caller_recall / caller_precision | > 0.9 / > 0.85 |

### num_ctx 충분성 metric

각 endpoint 의 LLM 호출 시 컨텍스트 토큰 사용량:
- p95 컨텍스트 토큰 < 16K (현재 default 8K, gemma4-e4b-16k Modelfile 권장)
- token_budget stopped_reason 발동률 < 5% (W7 token_budget 패턴)

### 합격 / 실패 정의

- **합격**: 모든 임계값 통과 → W16 진입 시 setup 그대로
- **부분 실패**: 임계값 1~3개 실패 → 해당 영역 별 부채 + W16 진입 (다른 영역)
- **전체 실패**: 임계값 50%+ 실패 → 마일스톤 재실행, 임계값 재검토 X (cherry-picking 회피), 코드 변경 우선

## 5. D91 측정 인프라 위치

**결정**: `ai-service/tests/eval/phase7/` — pytest eval 마커 활용 (재사용).

```
tests/eval/phase7/
├─ __init__.py
├─ conftest.py           — fixture (corpus loader, latency tracker, metric collector)
├─ measure_runtime.py    — 응답 시간 / 동시성 측정 (재사용 가능 helper)
├─ measure_accuracy.py   — endpoint 별 정확성 측정
├─ measure_token_usage.py — num_ctx 측정
├─ test_phase7_baseline_w7w9.py     — 통제 corpus 측정
├─ test_phase7_petclinic.py         — PetClinic 측정
├─ thresholds.py         — D90 임계값 dict (사전 박힌 값, 변경 X)
└─ phase7_corpus/
   └─ petclinic/        — clone 후 Java source 추출
```

### W17 monitoring prototype 으로 재사용

`measure_*.py` helper = W17 운영 monitoring 의 prototype. metric collector 가 OTel exporter 로 이동 가능 (현재 console exporter 활성).

### pytest 마커

```python
# pytest.ini 또는 pyproject.toml
[pytest]
markers =
    eval: standard eval (W6/W7/W11/W12 등)
    phase7_milestone: Phase 7 운영 검증 마일스톤 (W16 진입 직전)
```

실행:
```bash
pytest -m phase7_milestone -v
```

## 6. D92 결과 → 후속 결정 입력 path

측정 결과가 후속 결정의 input:

| 결과 | 후속 결정 |
|---|---|
| LLM fallback rate ≥ 10% | num_ctx hotfix (gemma4-e4b-16k Modelfile) |
| 응답 시간 p95 ≥ 10s | **D11 SSE 스트리밍 도입** (지금까지 오픈) |
| 응답 캐싱 hit 패턴 발견 | **D12 캐싱 도입** (지금까지 오픈) |
| Security 위험 영역 식별 | **D85 W16 보안 첫 단계 결정** (현재 TBD) |
| 사용자 검수 흐름 패턴 | **D86 버전 메타 위치 결정** (현재 TBD) |
| 산출물 view 패턴 | **D87 UI 프레임워크 결정** (현재 TBD) |
| W14 parse_valid 약함 | W14 Phase 2 (compile_pass_rate 도구) 우선순위 ↑ |
| W15 caller_recall 약함 | W15 Phase 2 (h) reflection 2회 search 우선순위 ↑ |

→ `phase7_milestone_results.md` 의 § "후속 결정 입력" 에 박힘.

## 7. 측정 흐름

```
1. corpus 준비
   ├─ 통제 corpus = w7+w9 (이미 박힘)
   └─ PetClinic = clone + Java source 추출 → tests/eval/phase7_corpus/petclinic/

2. 인덱싱 (RAG 영역)
   ├─ /api/index 호출 — 통제 corpus + PetClinic 별 collection
   └─ Qdrant 가용 가정 (W17 monitoring 도 동일)

3. baseline 측정 (통제 corpus, w7+w9)
   ├─ 모든 15 endpoint 호출
   ├─ 응답 시간 / 정확성 / num_ctx 측정
   ├─ thresholds 매칭
   └─ baseline 결과 → 임시 누적

4. 실 project 측정 (PetClinic)
   ├─ 동일 흐름
   ├─ generalization gap 측정 (baseline vs PetClinic)
   └─ 결과 누적

5. 결과 정리 → phase7_milestone_results.md
   ├─ 측정 raw 데이터
   ├─ 합격/실패 표
   ├─ generalization gap 분석
   └─ 후속 결정 입력 (D92 path)

6. memory 갱신
   ├─ W16 진입 결정 (보안 우선순위)
   ├─ D11/D12 결정 입력
   └─ 후속 부채 우선순위 재조정
```

## 8. 진입 직전 게이트

- [ ] **6 PR 머지 (사용자 액션)** — main 통합. 머지 순서:
  1. W4 부채 → 2. Phase5 W11 → 3. W12 → 4. W13 → 5. W14 → 6. W15
  - routers/dev.py W14+W15 conflict 해결 (~10줄 합치기)
- [ ] backend + ai-service + Qdrant 가동 가능 (Ollama gemma4:e4b 가용)
- [ ] PetClinic 가용 (https://github.com/spring-projects/spring-petclinic)
- [ ] 측정 인프라 (`tests/eval/phase7/`) 작성 완료

## 9. 진행 체크리스트 (Task #23~#29 매핑)

- [x] Task #23 — design 문서 (현재)
- [ ] Task #24 — 6 PR 머지 (사용자 액션)
- [ ] Task #25 — PetClinic corpus 수집
- [ ] Task #26 — 측정 자동화 인프라
- [ ] Task #27 — 통제 corpus baseline 측정
- [ ] Task #28 — PetClinic 실 측정
- [ ] Task #29 — `phase7_milestone_results.md` + 후속 결정

## 10. 후속 진입

- **W16 운영화** — 측정 결과 → 보안 우선순위 (D85) / 버전 메타 위치 (D86) / UI 프레임워크 (D87) 결정. 1차 매듭 = Spring Security 최우선 영역만 (W14/W15 분할 정신 답습).
- **W17 운영화 마지막** — 성능 최적화 (D11 스트리밍 / D12 캐싱) + 모니터링 (측정 인프라 prototype 활용) + Native 배포 (`SECURITY_TODO.md` 풀세트 + Flyway 안전장치 + jlink/Temurin tarball + systemd unit + TLS).

## 부록 A — D 시리즈 결정 입력

| # | 결정 | 측정 input |
|---|---|---|
| D85 | W16 Security 첫 단계 | 사용자 검수 흐름 패턴 + 위험 영역 식별 |
| D86 | 산출물 버전 메타 위치 | 사용자 view 패턴 + DB schema 영향 |
| D87 | UI 프레임워크 | 산출물 크기 / 사용자 검수 흐름 |
| D11 | SSE 스트리밍 활성 | 응답 시간 p95 분포 |
| D12 | 캐싱 도입 | 응답 hit 패턴 / 동일 query 빈도 |

## 부록 B — PetClinic corpus 정리 흐름

```bash
# 1. clone
git clone --depth 1 https://github.com/spring-projects/spring-petclinic.git \
  /tmp/petclinic

# 2. Java source 추출 (test 제외)
find /tmp/petclinic/src/main/java -name '*.java' \
  -exec cp {} ai-service/tests/eval/phase7_corpus/petclinic/ \;

# 3. 정답 set 라벨링 (자동)
#    - W4 callers/callees BFS → caller_recall / chain_edge_recall 정답
#    - W5 annotation 추출 → component_recall / crud_accuracy 정답
#    - W9 entity 분석 → entity_count / relationship_recall 정답

# 4. 정답 set sample 정성 (W14 risk_level / W15 caller risk_level)
#    - Tier 별 5~10 case 사람 검수
```

PetClinic 의 정답 set 자동 라벨링 가능 영역이 큼 (정형 truth 위주). 정성 라벨링 부담 작음.
