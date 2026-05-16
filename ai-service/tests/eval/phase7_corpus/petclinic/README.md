# Phase 7 milestone corpus — Spring PetClinic

**Source**: https://github.com/spring-projects/spring-petclinic (HEAD, shallow clone)
**License**: Apache License 2.0
**Extracted**: 2026-05-15
**Files**: 25 Java sources (package-info.java 제외)

## 도메인 분류

- **owner/** — Owner / Pet / PetType / Visit + Controller/Repository/Validator/Formatter
- **vet/** — Vet / Vets / Specialty + Controller/Repository
- **model/** — BaseEntity / NamedEntity / Person (추상 base)
- **system/** — CacheConfiguration / WebConfiguration / CrashController / WelcomeController
- (root) — PetClinicApplication / PetClinicRuntimeHints

## Service 레이어 부재 — generalization 검증 포인트

통제 corpus (w7+w9) = Service 풀세트 (UserService/OrderService).
PetClinic = **Service 레이어 X** — Repository 직접 사용.

→ W13 component 매트릭스에서 Service column 빈 row + W14 mock identification 도 Repository
만 (Service 의존성 X) — generalization gap 측정 자연 input.

## 정답 set 자동 라벨링

대부분 metric 의 정답은 정형 truth 기반 자동 추출 가능:
- caller_recall (W15) / chain_edge_recall (W12) — W4 multi-file callers/callees BFS
- component_recall (W13) — W5 annotation + 클래스명 suffix
- entity_count (W9) — `@Entity` annotation
- crud_accuracy (W11) — controller method 명 패턴 + entity 참조
- mockito_setup_correctness (W14) — W4 callees aggregation

정성 라벨링 (Phase 2 부채): risk_level (W15), description_quality (W8/W9/W10/W13).
