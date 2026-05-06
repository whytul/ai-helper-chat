# SECURITY TODO — NOT PRODUCTION READY

> **이 저장소는 인증·인가가 구현되어 있지 않습니다.** 어떤 환경(데모 포함)이든 외부 네트워크에 노출하기 전에 아래 항목을 반드시 처리하세요.

## 현재 상태 (2026-05-06)

- 모든 API가 **익명**으로 호출 가능
- backend / ai-service 모두 `X-User-Id` 헤더가 없으면 `"dev"`로 fallback
  - 코드 위치:
    - `backend/.../context/ApiRequestContextFilter.java` — `DEV_DEFAULT_USER`
    - `ai-service/.../context.py` — `DEV_DEFAULT_USER`
- 인가(역할/권한) 없음
- Rate limit / quota 없음
- 감사 로그는 콘솔로만 출력 (영속화 X)

## 프로덕션 배포 전 필수 항목

### 1. 인증 (Authentication)
- [ ] 인증 방식 결정: 사내 SSO (SAML/OIDC) / JWT / API Key 중 선택
- [ ] backend: Spring Security 도입, JWT 검증 필터 또는 SSO 연동
- [ ] ai-service: backend가 발급한 토큰 검증 또는 mTLS / 내부 네트워크 격리
- [ ] `DEV_DEFAULT_USER` fallback **제거** — 인증 실패 시 401 반환

### 2. 인가 (Authorization)
- [ ] 역할 모델 정의 (예: admin / developer / viewer / external)
- [ ] 엔드포인트별 권한 매핑
- [ ] 프로젝트/테넌트 스코핑이 필요한지 결정 (다중 고객 / 다중 팀 사용 시 필수)

### 3. API 보호
- [ ] 사용자별 / IP별 rate limit (LLM 비용 폭주 방지)
- [ ] 요청 페이로드 크기 제한
- [ ] CORS 정책 명시 (현재 기본값)
- [ ] 프롬프트 인젝션 검증 레이어

### 4. 감사 / 추적
- [ ] 감사 로그 영속화 (DB 또는 ELK 등) — 누가 / 언제 / 어떤 프롬프트
- [ ] LLM 응답 일부 로깅 정책 (개인정보 / 민감코드 마스킹)
- [ ] 로그 보존 기간 결정 (컴플라이언스 요구사항 확인)

### 5. 비밀 관리
- [ ] `.env`, API 키, 모델 라이선스 키 등 secret manager로 이전 (Vault, AWS Secrets Manager 등)
- [ ] CI/CD에서 secret 주입 방식 결정

### 6. 네트워크
- [ ] backend ↔ ai-service 간 통신 보호 (내부망만 / mTLS / 방화벽)
- [ ] Ollama / vLLM 엔드포인트 외부 노출 차단

## 검증 체크리스트

배포 게이트로 사용하세요. 모두 통과해야 운영 환경 배포 가능:

- [ ] 익명 호출이 401로 거부되는가
- [ ] `DEV_DEFAULT_USER` 문자열이 코드/설정에서 완전히 제거되었는가
- [ ] rate limit 동작 검증 (부하 테스트)
- [ ] 감사 로그가 외부 저장소에 쌓이는가
- [ ] secret이 코드/이미지에 박혀있지 않은가 (`gitleaks` 등 스캔 통과)
- [ ] 망분리 환경 요구사항 (해당 시) 충족
