# Cross-language contract fixtures

ai-service(Python/pydantic) ↔ backend(Java/Jackson) 사이에 오가는 페이로드의 **공유 골든 파일**.
양쪽 테스트가 동일한 JSON 파일을 읽어 자기 측 모델로 round-trip 시킨다.

## 작동 방식

- ai-service 테스트(`tests/test_sql_inference_contract.py`)는 pydantic `model_validate(...)` → `model_dump(...)` 라운드트립이 골든과 정확히 일치하는지 확인.
- backend 테스트(`backend/src/test/java/com/aihelper/contracts/SqlInferenceContractTest.java`)는 Jackson 으로 `FAIL_ON_UNKNOWN_PROPERTIES=true` 설정 후 DTO 로 역직렬화 → 다시 직렬화한 트리가 골든 트리와 동일한지 확인.

어느 한쪽이 스키마를 바꾸면 그쪽 라운드트립이 깨지지 않더라도 *반대편 테스트* 가 깨진다 → 양방향 drift 감지.

## 갱신 절차

1. 양쪽 모델(`SqlInferenceRequest`/`SqlInferenceResult` ↔ `InferRequest`/`InferResponse`) 동시 수정
2. 골든 JSON 파일 수정
3. 양쪽 테스트 동시 그린 확인

## 디렉토리

- `sql_inference/request.golden.json` — `POST /api/infer/sql` 요청 본문
- `sql_inference/response.golden.json` — `POST /api/infer/sql` 응답 본문
