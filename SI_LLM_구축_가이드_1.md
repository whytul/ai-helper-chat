# SI 산출물 자동 생성 + 개발 보조 LLM 구축 가이드 v2

> **2026년 5월 업데이트** — 1월 가이드 대비 변경 사항 반영
>
> **목적**: Java/Spring 프로젝트 소스를 분석하여 설계 산출물을 자동 생성하고,
> 개발 과정을 보조하는 자체 호스팅 LLM 시스템 구축
>
> **핵심 전제**: 자체 호스팅 (보안·망분리 환경 대응) · 하이브리드 아키텍처 (Java + Python)

---

## 변경 사항 요약 (v1 → v2)

지난 4개월간 변화가 컸어요. 핵심만 정리:

### 모델 영역 - 큰 변화

| 영역 | v1 (1월 기준) | v2 (5월 기준) |
|---|---|---|
| 메인 LLM | Gemma 2 9B | **Gemma 4 26B A4B** (MoE) |
| 코딩 특화 | Qwen 2.5 Coder 32B | **GLM-5, Kimi K2.5/K2.6, Qwen 3.5/3.6** |
| 컨텍스트 | 8K~32K | **128K~256K (Gemma 4), 1M (Qwen 3.6)** |
| 에이전트 능력 | 제한적 | **네이티브 Function Calling 표준화** |

### 인프라 영역

| 영역 | v1 | v2 |
|---|---|---|
| vLLM 버전 | 0.6 | **0.19+ (Gemma 4 day-one 지원)** |
| Apple Silicon | MLX·llama.cpp | **vLLM-Metal 출시 (4월부터)** |
| 서빙 옵션 | vLLM 단독 | **vLLM, SGLang, MAX 경쟁** |
| 임베딩 모델 | bge-m3 | **bge-m3 여전히 강세, Voyage·Cohere v4 등장** |

### 새로운 트렌드

1. **MoE 아키텍처가 표준화** — Gemma 4 26B A4B처럼 "총 파라미터 ≠ 활성 파라미터" 모델이 주류
2. **Thinking 모드** — 모든 신모델이 명시적 추론 모드 지원
3. **네이티브 멀티모달** — 텍스트·이미지·코드 통합 처리
4. **Agentic 워크플로우** — RAG에서 Agent 중심으로 진화
5. **GPU 서버리스 (Cloud Run)** — Spring Boot Native + Cloud Run으로 자바도 비용 효율적

---

## 1. 시스템 개요

### 1.1 무엇을 만드는가

**v1과 동일** — 코드베이스를 입력하면 다음을 자동 생성:

**설계 산출물**: ERD, 클래스/시퀀스 다이어그램, 컴포넌트 설계서, API 명세서
**분석 산출물**: CRUD 매트릭스, 메뉴-기능 매트릭스, 테이블 정의서, 호출 관계 그래프
**개발 보조**: 코드 리뷰 리포트, 단위 테스트 자동 생성, JavaDoc, 자연어 코드 검색

### 1.2 v2에서 새로 추가된 가능성

Gemma 4의 **256K 컨텍스트**와 **네이티브 멀티모달** 덕에 가능해진 것:

- **전체 파일 통째로 분석** (수천 줄 클래스도 한 번에)
- **여러 파일 동시 컨텍스트** (호출 체인 깊은 분석)
- **다이어그램·스크린샷 입력** (디자인 → 코드 매핑)
- **256K 컨텍스트 = 책 한 권 분량** (대형 SI 프로젝트도 일괄 처리)

### 1.3 핵심 설계 원칙

1. **하이브리드 아키텍처**: Java/Spring Boot + Python/FastAPI
2. **자체 호스팅 LLM**: Gemma 4 26B A4B + vLLM 0.19+
3. **RAG + Agent 결합**: 단순 RAG → Agentic RAG로 진화
4. **점진적 확장**: PoC → 검증 → 솔루션화

---

## 2. 기술 스택 (v2 업데이트)

### 2.1 전체 구성도

```
┌─────────────────────────────────────────────┐
│  Frontend (선택)                             │
│  - React + TypeScript                       │
│  - 또는 Spring Boot Thymeleaf               │
└─────────────────────────────────────────────┘
                    ↕ REST/gRPC (NEW)
┌─────────────────────────────────────────────┐
│  Backend - Java (Spring Boot 3.4+)         │
│  ─────────────────────────────────         │
│  - 코드 파싱 (JavaParser, tree-sitter)      │
│  - 호출 그래프 분석                          │
│  - 산출물 생성·출력                          │
│  - Spring AI 1.0 (NEW - LLM 클라이언트)     │
│  - 사용자 인증·권한                          │
│  - 메타데이터 관리                           │
└─────────────────────────────────────────────┘
                    ↕ HTTP/gRPC
┌─────────────────────────────────────────────┐
│  AI Service - Python (FastAPI)             │
│  ─────────────────────────────────         │
│  - LLM 추론 (vLLM 0.19+ + Gemma 4 26B A4B)  │
│  - 임베딩 생성 (bge-m3 또는 Qwen3-Embedding) │
│  - RAG 파이프라인                            │
│  - Agentic RAG (NEW - LangGraph)            │
└─────────────────────────────────────────────┘
                    ↕
┌─────────────────────────────────────────────┐
│  Data Layer                                 │
│  - Qdrant (벡터 DB)                         │
│  - PostgreSQL (메타데이터·호출 그래프)        │
│  - Redis (캐시)                             │
│  - MinIO/S3 (산출물 파일)                   │
└─────────────────────────────────────────────┘
```

### 2.2 모델 선택 가이드 (v2)

#### 메인 LLM 후보

| 모델 | 파라미터 | 활성 | 컨텍스트 | 한국어 | 코딩 | M1 Pro 32GB | RTX 4090 | 라이선스 |
|---|---|---|---|---|---|---|---|---|
| **Gemma 4 26B A4B (MoE)** | 26B | 4B | 256K | ◎ | ◎ | ✅ (빠듯) | ✅ | Apache 2.0 |
| Gemma 4 31B Dense | 31B | 31B | 256K | ◎ | ◎ | ❌ | ✅ | Apache 2.0 |
| Gemma 4 E4B | 4B | 4B | 128K | ○ | ○ | ✅ (여유) | ✅ | Apache 2.0 |
| Qwen 3.5 35B-A3B | 35B | 3B | 1M | ◎ | ◎ | ⚠️ | ✅ | Apache 2.0 |
| Kimi K2.5/K2.6 | 1T | 32B | 256K | ◎ | ◎◎ | ❌ | ❌ | MIT |
| GLM-5 | - | - | 203K | ○ | ◎◎ | ❌ | ⚠️ | 오픈 |
| DeepSeek V4 | - | - | 128K | ○ | ◎ | ❌ | ⚠️ | 오픈 |

**선택 가이드**:

- **개인 개발 (M1 Pro 32GB)**: Gemma 4 26B A4B INT4 또는 E4B
- **소규모 사내 운영 (RTX 4090)**: Gemma 4 26B A4B AWQ
- **본격 운영 (A100)**: Gemma 4 31B Dense 또는 Qwen 3.5 35B-A3B
- **최강 코딩 능력 (예산 충분)**: Kimi K2.6 (단, 인프라 부담 큼)

**제 추천: Gemma 4 26B A4B**
- MoE 구조로 4B 속도 + 26B 품질
- 256K 컨텍스트
- Apache 2.0 (상업 자유)
- 멀티모달 (텍스트 + 이미지)
- vLLM day-one 지원

#### 임베딩 모델

| 모델 | 차원 | 한국어 | 코드 | 비고 |
|---|---|---|---|---|
| **bge-m3** | 1024 | ◎ | ○ | 여전히 표준 |
| Qwen3-Embedding-8B | 4096 | ◎ | ◎ | 최신, MRL 지원 |
| Voyage-3-large | 1024 | ○ | ◎ | 유료 API |
| Cohere Embed v4 | 1024-3072 | ○ | ○ | 멀티모달 |
| Gemini Embedding 001 | 768/1536/3072 | ○ | ○ | API |
| Jina v4 | 2048 | ○ | ◎ | 비상업 라이선스 |

**제 추천: bge-m3** (자체 호스팅, 무료, 한국어 강함)
- **대안**: Qwen3-Embedding-8B (코드 임베딩 더 강함, 자체 호스팅)
- 상업 사업이면 Voyage·Jina 비추 (라이선스/API 의존)

### 2.3 Backend 스택 (Java)

| 영역 | 기술 | 버전 | 비고 |
|---|---|---|---|
| 언어/런타임 | Java | **21 LTS** | 17도 OK |
| 프레임워크 | Spring Boot | **3.4+** | Spring AI 1.0 정식 |
| **NEW** Spring AI | **1.0** | LLM 통합 표준 |
| 빌드 | Gradle | 8.x | |
| ORM | Spring Data JPA | 3.x | |
| DB | PostgreSQL | 16 | pgvector 0.8+ |
| 코드 파싱 | JavaParser | 3.26+ | |
| 다국어 파싱 | tree-sitter | 0.22+ | |
| Excel | Apache POI | 5.3+ | |
| HWP | 한컴 SDK | - | 공공 필수 |
| 다이어그램 | PlantUML | - | |
| 캐시 | Spring Cache + Redis | 7.x | |
| 보안 | Spring Security | 6.x | |

### 2.4 AI Service 스택 (Python)

| 영역 | 기술 | 버전 | 비고 |
|---|---|---|---|
| 언어 | Python | **3.12+** | |
| 웹 프레임워크 | FastAPI | **0.115+** | gRPC도 검토 |
| **LLM 서빙** | **vLLM** | **0.19+** | Gemma 4 day-one |
| **대안** | **SGLang** | latest | Reasoning 우수 |
| 메인 모델 | Gemma 4 26B A4B | - | AWQ INT4 |
| 임베딩 | sentence-transformers + bge-m3 | latest | |
| 벡터 DB | qdrant-client | 1.12+ | |
| 코드 파싱 | tree-sitter-languages | latest | |
| **NEW Agent** | **LangGraph** | **0.2+** | Agentic RAG |
| RAG 평가 | DeepEval, RAGAS | latest | |

### 2.5 GPU 사양 가이드 (v2 업데이트)

| 단계 | GPU | VRAM | Gemma 4 26B 처리량 | 비용 |
|---|---|---|---|---|
| PoC | RTX 4090 | 24GB | 600-800 tok/s (배치) | 300만원 |
| 운영 (소형) | **RTX 5090** | 32GB | 1,000+ tok/s | 500만원 |
| 운영 (중형) | A100 40GB | 40GB | 1,500 tok/s | 1,500만원 |
| 운영 (대형) | A100 80GB | 80GB | 2,500 tok/s | 3,000만원 |
| 최신 | **B200** | 192GB | 4,000+ tok/s | 1억원+ |
| Apple | M3/M4 Max 64GB | 64GB | 75 tok/s (단일) | 600만원 |
| Apple | M3 Ultra 192GB | 192GB | 100 tok/s (단일) | 1,200만원 |

**RTX 5090 (32GB)** 이 출시되면서 4090과 거의 같은 가격에 메모리 33% 추가. 새로 사면 5090 권장.

---

## 3. 핵심 컴포넌트 설계 (v2 업데이트)

### 3.1 코드 파싱 모듈 (Java)

**v1과 동일** — JavaParser + tree-sitter 조합이 여전히 표준이에요.

이 부분은 LLM 발전과 무관하게 안정적입니다.

#### 분석 대상 확장 (v2 진행 중)

원 가이드는 JPA 중심을 가정했지만 한국 SI 현장은 **MyBatis 비중이 여전히 큼**. 따라서 백엔드는 다음을 모두 분석:

- **Java source** (JavaParser): 클래스/메서드/어노테이션 트리 + fqId. (Phase 2 W3)
- **JPA Entity** (`@Entity`, `@Table`, 관계 어노테이션 → `EntityAnalysis`). (Phase 2 W5)
- **MyBatis Mapper XML** + Java `@Mapper` 인터페이스 매칭 (namespace + id ↔ Java 메서드 fqId). (Phase 2 W5)
  - 동적 SQL 태그(`<where>`/`<set>`/`<trim>`/`<if>`/`<choose>`/`<foreach>`/`<include>`)는 정형 평면화 → 단일 SQL 문자열.
  - cross-mapper `<include refid="ns.id"/>` 도 bundle 분석 시 인라인 (`POST /api/analyze/mybatis-bundle`).
- **SQL 본문** (jsqlparser): MyBatis 토큰(`#{...}`/`${...}`) → `?` 치환 후 파싱. SELECT/INSERT/UPDATE/DELETE/MERGE 정규화. (Phase 2 W5)
- **Controller API** (`@RestController` + `@RequestMapping`/verb 어노테이션 → endpoint + path variable/request param/body 분류). (Phase 2 W5)

### 3.2 RAG 인덱싱 파이프라인 (v2 강화)

#### 청킹 전략의 변화

**v1**: 메서드 단위 청킹 + 메타데이터
**v2**: 메서드 단위 + **계층적 컨텍스트** (256K 컨텍스트 활용)

```python
{
    "id": "com.company.UserService.createUser",
    "code": "public User createUser(UserDto dto) { ... }",
    "context_layers": {  # NEW - 계층적 컨텍스트
        "method": "직접 메서드 코드",
        "class": "포함 클래스 전체",        # 새로 추가
        "package": "패키지 컨텍스트 요약",   # 새로 추가
        "module": "모듈 의존성 그래프"       # 새로 추가
    },
    "metadata": {
        "type": "method",
        "name": "createUser",
        "class": "UserService",
        "package": "com.company.user.service",
        "annotations_class": ["@Service", "@Transactional"],
        "annotations_method": ["@Override"],
        "imports_used": ["UserDto", "User", "UserRepository"],
        "calls": ["UserRepository.save", "PasswordEncoder.encode"],
        "called_by": ["UserController.signup"],
        "tables_accessed": ["USER", "USER_ROLE"],
        "file": "src/main/java/.../UserService.java",
        "line_range": [45, 78]
    },
    "embedding_text": "..."
}
```

**256K 컨텍스트의 의미**: 이전엔 메서드 1개만 LLM에 보냈지만, 이제는 **메서드 + 호출하는 메서드들 + 사용하는 엔티티 전체**를 한 번에 보낼 수 있어요.

> **운영 제약: 망분리 + Docker 미가용 가정 (2026-05 추가)** — 이하 §3.2/§3.3 인프라 결정에 공통 적용
>
> 운영 환경에 **Docker 데몬 자체가 없을 확률이 큼** (망분리 SI 사이트). 따라서:
> - 벡터 DB / 임베딩 서빙 / Agent 런타임 모두 **bare-metal binary 또는 jlink·PyInstaller 패키징 가능** 이 컷 조건. Docker-only 솔루션은 운영 부적격.
> - Qdrant 는 single-binary tar.gz 공식 지원 → OK. pgvector(이미 PG 운영 중)도 인프라 단순성 가치로 비교 검토 대상.
> - dev/CI 머신은 Docker 가용 (testcontainers 등). 운영 산출물에 Docker 의존 침투 X.
> - 코드/설정은 env-var 추상화로 통일 → Docker↔Native 전환 시 *애플리케이션 변경 거의 0*. 차이는 W17 패키징(systemd/TLS 트러스트스토어/디렉토리·계정 권한) 영역.

### 3.3 Agentic RAG 도입 (v2 신규)

**v1**: 단순 RAG (검색 → 생성)
**v2**: Agentic RAG (LLM이 도구를 직접 호출하며 추론)

```python
# v1 방식 - 정적 RAG
chunks = vector_db.search(query, top_k=10)
prompt = build_prompt(query, chunks)
response = llm.generate(prompt)

# v2 방식 - Agentic RAG (LangGraph)
from langgraph.graph import StateGraph

# 도구 정의
tools = [
    {"name": "search_code", "func": vector_db_search},
    {"name": "get_call_chain", "func": call_graph_query},
    {"name": "get_db_schema", "func": db_schema_query},
    {"name": "get_class_hierarchy", "func": class_hierarchy_query},
]

# LLM이 알아서 적절한 도구 호출
graph = StateGraph()
graph.add_node("agent", llm_with_tools)
graph.add_node("tools", tool_executor)
graph.add_edge("agent", "tools")
graph.add_edge("tools", "agent")  # 필요시 반복

# 결과: LLM이 스스로 여러 단계 추론
# "createUser 메서드의 영향 분석해줘"
# → search_code("createUser") 
# → get_call_chain("createUser")
# → get_db_schema(["USER", "USER_ROLE"])
# → get_class_hierarchy("UserService")
# → 종합 답변 생성
```

이게 **CRUD 매트릭스, 시퀀스 다이어그램 같은 복잡한 산출물 생성에 결정적**이에요. 이전엔 사람이 워크플로우를 코딩했는데, 이제는 LLM이 알아서 합니다.

### 3.4 산출물 생성기 (v2 강화)

#### 256K 컨텍스트 활용 — 새로운 가능성

**v1 방식 (8K 컨텍스트 시대)**:
```python
# 큰 클래스를 작게 나눠서 여러 번 호출
chunks = split_class(large_class, max_tokens=4000)
results = []
for chunk in chunks:
    result = llm.generate(chunk)
    results.append(result)
final = merge_results(results)  # 종종 일관성 깨짐
```

**v2 방식 (256K 컨텍스트)**:
```python
# 큰 클래스도 통째로
result = llm.generate(entire_class + related_files)
# 일관성 보장, 추론 품질↑
```

#### 새로운 산출물 — 멀티모달 활용

**v1에는 없던 기능**:

```python
# 화면 디자인 → 컴포넌트 설계서
design_image = "screenshots/dashboard.png"
prompt = "이 화면의 컴포넌트 구조를 분석해서 React 컴포넌트 설계서를 작성하세요"
result = gemma4.generate(prompt, images=[design_image])

# ERD 이미지 → JPA 엔티티 코드
erd_image = "diagrams/erd.png"  
prompt = "이 ERD를 JPA 엔티티로 구현하세요"
result = gemma4.generate(prompt, images=[erd_image])
```

Gemma 4의 멀티모달이 SI 산출물 양방향 변환을 가능하게 해요.

### 3.5 LLM 서비스 (Python) - vLLM 0.19+

#### 새로운 서빙 옵션 비교

| 프레임워크 | 강점 | 약점 | 추천 |
|---|---|---|---|
| **vLLM 0.19+** | 표준, 안정, Gemma 4 day-one | 일반적 | **메인 추천** |
| **SGLang** | Reasoning 모델 최적화 | 학습 곡선 | 추론 헤비 시 |
| **MAX (Modular)** | NVIDIA B200 15% 빠름 | 베타 | 대규모 운영 |
| **Ollama** | 가장 쉬움, 셋업 빠름 | 운영 기능 부족 | 개발·PoC |
| **LM Studio** | GUI, 비개발자 | 운영 부적합 | 데모 |

#### vLLM 0.19+ Gemma 4 26B A4B 셋업

```bash
# Docker 권장 (가장 안정)
docker run --gpus all \
  -p 8000:8000 \
  -v ~/.cache/huggingface:/root/.cache/huggingface \
  vllm/vllm-openai:gemma4 \
  --model google/gemma-4-26B-A4B-it \
  --quantization awq \
  --dtype bfloat16 \
  --max-model-len 32768 \
  --gpu-memory-utilization 0.90 \
  --enable-auto-tool-calling \
  --enable-expert-parallelism

# 또는 PyPI 설치
pip install "vllm>=0.19.0"
vllm serve google/gemma-4-26B-A4B-it \
  --quantization awq \
  --max-model-len 32768 \
  --enable-auto-tool-calling
```

**중요 변경 사항**:
- `--enable-auto-tool-calling`: Function Calling 네이티브 지원 (NEW)
- `--enable-expert-parallelism`: MoE 최적화 (NEW)
- `--max-model-len`: 256K까지 가능하지만 메모리 부담. 실용적으로 32K~64K 권장

#### Spring Boot에서 호출 (Spring AI 1.0)

```java
// build.gradle
dependencies {
    implementation 'org.springframework.ai:spring-ai-openai-spring-boot-starter:1.0.0'
}

// application.yml
spring:
  ai:
    openai:
      base-url: http://localhost:8000/v1
      api-key: not-needed
      chat:
        options:
          model: google/gemma-4-26B-A4B-it
          temperature: 0.3

// Java 코드
@Service
public class ArtifactGenerationService {
    private final ChatClient chatClient;
    
    public ArtifactGenerationService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }
    
    public String generateErd(List<EntityInfo> entities) {
        return chatClient.prompt()
            .system("당신은 ERD 전문가입니다.")
            .user("다음 엔티티로 PlantUML ERD 작성: " + entities)
            .call()
            .content();
    }
}
```

**Spring AI 1.0이 정식 출시**되면서 Java에서 LLM 호출이 훨씬 깔끔해졌어요.

> **v2 진행 중 변경 (2026-05)**: 본 프로젝트는 **Spring AI 를 backend 에서 제거**하고 Java→Python(ai-service) 호출 → Python→LLM 호출 구조로 분리. 이유: backend 가 직접 LLM 을 부르면 Python 측의 LangGraph/Agent/RAG 자산을 활용 못함. backend 는 비즈니스/분석/메타데이터에 집중, ai-service 가 LLM 게이트웨이 단일 책임. RAG/Agent 들어올 때 Spring AI 재도입 여부 재검토(D7).

### 3.6 정형 우선 + LLM fallback 패턴 (v2 진행 중)

분석/추론 모듈이 LLM 을 쓰는 표준 골격. **결정성·감사가능성을 우선**하고 LLM 은 정형 경로가 실패할 때만 호출:

```
┌─ 정형 파서 (jsqlparser / JavaParser / regex) ─┐
│  성공 → confidence=HIGH, 결과 그대로 반환     │
│  실패 → fallback 호출                         │
└──────────────────────────────────────────────┘
         │ 실패 시
         ▼
┌─ LLM fallback (ai-service /api/infer/*) ─────┐
│  ① JSON 스키마 강제 (provider 측)             │
│  ② Pydantic 재검증 (코드)                     │
│  ③ 재시도 (피드백 포함)                        │
│  ④ 캐시 (입력 해시)                           │
│  ⑤ 그라운딩 (knownTables/knownTypes 등)       │
│  ⑥ confidence 강등 (그라운딩 미스 시 → LOW)   │
└──────────────────────────────────────────────┘
```

W5 에서 SQL 분석에 정착 (`SqlAnalysisCoordinator` + `HttpSqlInferenceFallback`). Phase 4 산출물 생성기들(ERD/CRUD/시퀀스/컴포넌트 설계서) 도 이 패턴을 답습 — 정형 골격을 먼저 짜고, LLM 은 빈칸 메우기 + 자연어 요약에 한정.

**`SqlAnalysis.confidence` 필드 (HIGH/MEDIUM/LOW)** 가 사용자 검수 우선순위 노출의 핵심. Phase 5 CRUD 매트릭스 / Phase 6 영향 분석 등 신뢰도 메타정보가 필요한 산출물 UI 에 그대로 활용.

### 3.7 영속화 / 조회 API (W4 진행 결과)

분석 결과를 PostgreSQL 16 에 저장하고 fqId 기준 그래프 탐색 가능. v1/v2 가이드 원문은 스키마 윤곽만 보여주고 운영 도구를 명시 안 했음 — 실제 구현 도입:

- **마이그레이션**: Flyway. 파일명 `V<yyyyMMddHHmmss>__<설명>.sql` (운영 안전장치 풀세트는 운영 진입 직전 박음).
- **부모 메타**: `analysis_runs(id, kind, created_by, created_at)` — 모든 분석 결과의 부모. `created_by` 는 `X-User-Id` 헤더 (D1 미니 결정 — single-tenant 가정).
- **자식 결과**: 현재 `call_edges(id, analysis_run_id FK CASCADE, caller_fq_id, callee_fq_id, kind, resolved)`. Phase 4 들어가면 `mapper_statements` / `entity_columns` / `controller_endpoints` 등 동일 패턴으로 추가.
- **JPA**: Spring Data JPA repository (`AnalysisRunRepository`, `CallEdgeRepository`) — 메서드 이름 규칙으로 쿼리 자동 생성. `caller_fq_id` / `callee_fq_id` 인덱스가 받쳐줌.
- **API**:
  - `POST /api/analyze/call-graph` — 분석 + 영속화, 응답에 `runId`.
  - `GET /api/analyze/runs/{runId}/edges` — 한 분석 결과 조회.
  - `GET /api/analyze/callers/{calleeFqId}` — 역방향(누가 호출하나). Phase 5 영향 분석에 핵심.
  - `GET /api/analyze/callees/{callerFqId}` — 정방향.
- **테스트 레인**: `:test` (단위, in-memory) / `:integrationTest` (testcontainers postgres 자동 spawn) 분리. testcontainers 1.21.x BOM override (1.20.x 의 docker-java 가 Docker API 1.32 hardcode → OrbStack/최신 daemon reject).

---

## 4. 단계별 구축 로드맵 (v2 업데이트)

### Phase 0: 사전 준비 (1주)

- [ ] GPU 서버 확보 (**RTX 4090 또는 5090**) — 미진행, 추후 운영 환경 결정 시
- [ ] **M1 Pro 32GB 이상 맥북** (개발용, Gemma 4 26B A4B 가능) — 사용자 보유 하드웨어로 26B 불가, e4b로 대체
- [x] Java 21 LTS, Python 3.12+ 환경
- [ ] Docker, Docker Compose 설치 — 현 단계 미사용 (망분리 고려, 로컬 프로세스로 운용)
- [ ] **Gemma 4 라이선스 동의** (Google AI Studio) — 사용자 확인 필요
- [ ] 샘플 분석 대상 Spring Boot 프로젝트 — Phase 2 진입 시 필요

### Phase 1: 기반 인프라 (2주)

#### Week 1
- [ ] PostgreSQL 16, Redis 7, Qdrant 1.12+ Docker Compose — Phase 3 진입 시 (RAG/영속화)
- [x] Spring Boot 3.4 + Spring AI 1.0 프로젝트 — Spring Boot 3.4.5 도입. **Spring AI는 Phase 1 W2에서 제거** (LLM 호출은 ai-service 위임 구조로 이행, `SECURITY_TODO.md`/PR 이력 참고)
- [x] FastAPI 프로젝트 — `ai-service/`, FastAPI 0.115+ on uv/Python 3.12, 모듈 분리(schemas/services/routers/llm/middleware/errors/telemetry)
- [ ] **vLLM 0.19+ Docker로 Gemma 4 26B A4B 서빙** — 하드웨어 제약으로 **Ollama + gemma4:e4b** 채택. 운영 진입 시 vLLM/26B로 갈아끼움 (env var `LLM_BASE_URL`/`LLM_MODEL` 변경만)
- [x] 동작 확인 — backend → ai-service → Ollama 풀체인 검증 완료

#### Week 2
- [x] Java ↔ Python 통신 (REST + gRPC 옵션) — REST 기반, 서비스 레이어 시그니처를 protobuf 친화적으로 정리해 향후 gRPC 전환 비용 최소화
- [ ] Spring Security 인증·권한 — **의도적 연기**. 가벼운 토대(`X-User-Id`/`X-Request-Id` 헤더 + MDC/contextvars)만 박고 풀 인증은 운영 진입 직전 (`SECURITY_TODO.md` 참고)
- [x] 로깅·모니터링 (OpenTelemetry) — micrometer-tracing-bridge-otel(backend) + opentelemetry-sdk(ai-service). 콘솔 익스포터 항상 ON, OTLP는 env var 토글, Docker 의존성 0
- [x] CI/CD 파이프라인 — **offline-first**. `make check` 단일 진입점(ruff/Spotless/pytest/JUnit/gitleaks). GitHub Actions YAML은 옵션 아티팩트(`.github/workflows/`)

**완료 기준**: 사용자 → Spring Boot → Gemma 4 → 응답 흐름 동작 → ✅ 충족 (단, "Gemma 4"는 e4b)

### Phase 2: 코드 분석 엔진 (3주)

**v1과 거의 동일**. JavaParser는 안정적인 영역. v2 진행 중 보강 사항: **분석 대상이 JPA 만이 아니라 MyBatis 도 포함** (사용자 결정, SI 현실 반영) — Mapper XML + Java `@Mapper` 인터페이스 매칭, namespace.id 로 statement 식별, 동적 SQL flatten 후 jsqlparser 정형 분석.

- [x] Week 3: JavaParser 단일 파일 파싱 — `com.aihelper.analysis`, `POST /api/analyze/file`. 출력 `JavaSourceAnalysis(packageName, imports, types)` 트리, fqId 부여, ParseProblemException → 400.
- [x] Week 4: 호출 관계 추출 + PostgreSQL 저장 — JavaParser symbol-solver 기반 `CallGraphExtractor` (단일 파일, 외부 unresolved graceful), 생성자 호출 포함 (W3 보류분 함께 처리). 영속화 토대(`analysis_runs` 부모 / `call_edges` FK CASCADE) + 조회 API 3개 (run/callers/callees). testcontainers 도입 + repository/e2e 통합 테스트. 다중 파일/source set 입력은 D3-c 로 Phase 4 정확도 보강 시점에 합류. 자세한 구조는 §3.7 참조.
- [x] Week 5: JPA 엔티티 분석 (`POST /api/analyze/entities`), Controller API 추출 (`POST /api/analyze/controllers`), **MyBatis Mapper 분석** (`POST /api/analyze/mybatis`, bundle 형태 `POST /api/analyze/mybatis-bundle` 로 cross-mapper `<include refid="ns.id"/>` 인라인), **동적 SQL Flattener** (`<where>`/`<set>`/`<trim>`/`<if>`/`<choose>`/`<foreach>`/`<include>`), **SQL 본문 분석** (jsqlparser 5.0), **LLM 추론 fallback** 체인 (정형 실패 시에만 ai-service `/api/infer/sql` 호출). 자세한 패턴은 §3.6 참조.

### Phase 3: RAG 파이프라인 (2주) — **완료 (2026-05-12)**

#### Week 6 - 기본 RAG (결정 2026-05-11: **bge-m3 + bge-reranker-v2-m3 + Qdrant**, 단계 분리)

**W6-1 retrieval-only baseline** — 완료 (2026-05-11~12)
- [x] **bge-m3 임베딩** — **dense + sparse 2 mode 채택** (Multi-Functionality 중). multi-vec(ColBERT)는 영구 미채택 — 저장 비용 32x↑ + reranker(W6-2)가 동일 역할 중복. Qwen3-Embedding-8B 비교는 운영 GPU 결정 후 보류. (W6-1A)
- [x] **Qdrant 1.12+** 인덱싱 (단일 통합 컬렉션 `code_chunks`, dense+sparse named vectors, startup ensure 패턴). 운영=single-binary tar.gz + systemd, dev/CI=docker. pgvector 는 fallback 옵션으로 보류(전환 시 재인덱싱 1회). (W6-1B)
- [x] 하이브리드 검색 — Qdrant Query API prefetch dense+sparse → Fusion.RRF. PG tsvector BM25 는 Qdrant hybrid 로 충분해서 미도입.
- [x] Java/Controller/MyBatis/JPA 청크 추출 + 인덱싱 wiring (W6-1C-1/C-2). 자연 키 형식 확정.
- [x] payload 운영 메타 보강 — `_text` / `_indexed_at` / `_embedding_model` / `_model_version` / `_token_count` / `_ingestion_user`.
- [x] baseline 측정 (W6-1D, `docs/eval/W6-1D_baseline.md`): **Recall@10 = 0.9667 / nDCG@10 = 0.8753 / MRR = 0.8467** (가상 SI 도메인 20 청크 / 15 query). 평가 인프라(`ai-service/evaluation/`, pytest `eval` 마커) 동반.

**W6-2 reranker 추가** — 완료 (2026-05-12, `docs/eval/W6-2_design.md` / `W6-2_reranker_ab.md`)
- [x] **bge-reranker-v2-m3** cross-encoder 재정렬. 구현은 **transformers 직접 사용** (FlagEmbedding 1.4.0 의 FlagReranker 는 transformers 5.x 호환 ❌). lazy singleton + CPU/GPU 자동 분기 + max_length=512 + single-logit `view(-1).float()` + normalize(sigmoid) 옵션.
- [x] API 설계: `SearchRequest.rerank` opt-in + `rerank_candidates` (단일 식 `N = rerank ? rerank_candidates : top_k`, `prefetch = N×4`). `SearchHit.retrieval_score` 신규 필드(rerank on 시 RRF 원본 보존). 상한은 service env `MAX_RERANK_CANDIDATES` (운영 정책 vs schema contract 역할 분리).
- [x] W6-1 baseline 대비 A/B 측정 (동일 인덱싱 상태, `run_ab`): **Δ Recall@10 +0.0333 / nDCG@10 +0.0650 / MRR +0.0756**. 2-hop 부분 회수 회복 + 의도 일치 top-1 정정에서 큰 가치.

**D9 — 자유 경로 데모 (W7 전 prototype, 2026-05-12)** — `docs/eval/D9_ask_prototype_design.md`
- [x] 단순 RAG endpoint `POST /api/ask` — 검색(rerank opt-in W6-2 일관) → token budget prefix slice → system 프롬프트 stuff (footnote `[N]` 인용, 청크 ID 미노출 — 작은 모델 환각 방어, "근거 없으면 모른다" 지시) → chat → `_validate_citations` 후처리.
- [x] `AskResponse` 6개 메타 모두 항상 존재 (Optional 회피): answer/citations/chunks_in_context/context_token_count/truncated/hallucinated_citations. **빈 검색이면 LLM 호출 회피 + 고정 응답** (비용·지연 0 + 환각 방어).
- [ ] 운영 setup 부채 — `OLLAMA_CONTEXT_LENGTH=16384` 또는 Modelfile `PARAMETER num_ctx 16384` (Ollama OpenAI 호환 API 가 `num_ctx` 미지원, 운영 시 컨텍스트 잘림 방지). W17 진입 시.
- [ ] D11 — 스트리밍(SSE + citations-first event) 오픈.
- [ ] D12 — 답변 캐싱 오픈 (schema 옵션도 미리 안 박음).

#### Week 7 - **Agentic RAG (NEW)** — 다음 진입
- [ ] LangGraph 기반 Agent 워크플로우 (D7-A 결정: Python(ai-service) 측에 박음. Spring AI 미도입)
- [ ] Function Calling 통합 (Gemma 4 네이티브)
- [ ] 다단계 추론 검증

**완료 기준**: "createUser의 영향 분석" → LLM이 자동으로 여러 도구 호출하여 분석

### Phase 4: 산출물 생성 - 1차 (3주) — **순서 변경 (D8-B 결정, 2026-05-12)**

가이드 원래 순서 (ERD → API 명세 → 테이블 정의서) 에서 **API 명세 먼저** 로 조정. 이유: Controller 청크(W6-1C-2 완료) 만으로 산출 가능 — 입력 단일·LLM 1턴, 빠른 가치 검증·이해관계자 데모 친화. ERD 는 통합 결과물 성격이라 다음, 테이블 정의서는 ERD 와 묶이므로 마지막.

- Week 8: **API 명세서** (멀티모달로 Swagger UI 스크린샷 분석 추가 가능) — 가이드 원래 W9 였음
- Week 9: ERD (256K 컨텍스트로 한 번에 처리) — 가이드 원래 W8 였음
- Week 10: 테이블 정의서

### Phase 5: 산출물 생성 - 2차 (3주)

- Week 11: CRUD 매트릭스 (**Agentic RAG 적극 활용**)
- Week 12: 시퀀스 다이어그램 (호출 체인 깊이 ↑)
- Week 13: 컴포넌트 설계서

### Phase 6: 개발 보조 기능 (2주)

#### Week 14 - 기본
- [ ] 단위 테스트 자동 생성
- [ ] JavaDoc 자동 생성
- [ ] 코드 리뷰 보조

#### Week 15 - **Agentic 기능 (NEW)**
- [ ] **자율 리팩토링** ("이 패키지 정리해줘" → LLM이 분석·실행)
- [ ] **변경 영향 분석 + 자동 테스트 수정**
- [ ] **버그 자동 수정 제안 (Multi-step)**

### Phase 7: 운영화 (2주)

- Week 16: UI, 권한 (Spring Security 풀세트 — `SECURITY_TODO.md` 처리), 산출물 버전 관리
- Week 17: 성능 최적화, 모니터링, 사용자 피드백 + **Native 배포 패키징** (jlink 커스텀 런타임 또는 Temurin tarball 동봉 / systemd unit / TLS·사내 CA 트러스트스토어 / 데이터·로그 디렉토리 표준 / 서비스 계정 권한 / 사내 PG·Qdrant 헬스체크 룰 / Flyway 운영 안전장치 풀세트 — `clean-disabled` / `validate-on-migrate` / `out-of-order=false` / `baseline-on-migrate=false` / `placeholder-replacement=false` / `mixed=false`)

**총 17주 (약 4개월)** — v1과 동일

### Phase 8 (NEW): RAG 평가·개선 (지속)

v2에서 새로 추가된 단계.

- [ ] **DeepEval로 산출물 품질 자동 평가**
- [ ] **RAGAS 메트릭** (Faithfulness, Answer Relevance)
- [ ] CI/CD에 LLM 평가 통합
- [ ] 지속적 프롬프트 튜닝

```python
# DeepEval 예시
from deepeval import evaluate
from deepeval.metrics import FaithfulnessMetric, AnswerRelevancyMetric

test_cases = [
    {
        "input": "createUser 메서드의 호출 체인은?",
        "actual_output": llm_response,
        "expected_output": ground_truth,
        "context": retrieved_chunks
    }
]

results = evaluate(test_cases, metrics=[
    FaithfulnessMetric(threshold=0.8),
    AnswerRelevancyMetric(threshold=0.8)
])
```

LLM 시스템도 일반 소프트웨어처럼 **테스트·CI·평가**가 필수가 됐어요. 이게 가장 큰 트렌드 변화.

---

## 5. 프로젝트 구조 (v2)

**v1과 거의 동일**, 다만 추가:

```
si-llm-platform/
├── ai-service/
│   ├── src/
│   │   ├── agents/                  # NEW
│   │   │   ├── code_analysis_agent.py
│   │   │   ├── artifact_agent.py
│   │   │   └── workflows.py         # LangGraph 워크플로우
│   │   ├── evaluation/              # NEW
│   │   │   ├── deepeval_tests.py
│   │   │   └── ragas_metrics.py
│   │   └── ... (기존)
│
├── backend/
│   └── src/main/java/.../
│       ├── ai/
│       │   ├── SpringAiClient.java  # NEW (Spring AI 1.0)
│       │   └── ToolDefinitions.java # NEW (Function Calling)
│       └── ...
```

### Docker Compose 업데이트

> **Native 병행 (2026-05 추가)** — 운영 환경 Docker 미가용 가능성 높음. 아래 compose 는 **dev/CI 전용** 으로 간주. 운영 산출물은 같은 컴포넌트의 native 변형이 항상 함께 존재해야 하며, 컷 조건 = "native 배포 가능".
>
> | 컴포넌트 | Docker (dev/CI) | Native (운영) |
> |---|---|---|
> | postgres | `postgres:16-alpine` | 사내 PG 인스턴스 (env `SPRING_DATASOURCE_*` + TLS 트러스트스토어) |
> | qdrant | `qdrant/qdrant` | `qdrant` 단일 바이너리 tar.gz + systemd |
> | redis | `redis:7-alpine` | 사내 Redis 또는 캐싱 미사용(검토) |
> | ai-service | Dockerfile | uv venv + systemd, 또는 PyInstaller onefile |
> | vllm/ollama | 공식 이미지 | bare-metal binary, GPU 드라이버는 사내 표준 |
> | backend | Dockerfile | jlink 커스텀 런타임 또는 Temurin tarball 동봉 + systemd |
>
> 자세한 패키징 작업은 **Phase 7 W17**. 애플리케이션 코드/설정은 env-var 추상화로 두 옵션 무차별.

```yaml
version: '3.8'

services:
  postgres:
    image: postgres:16-alpine
    # ...

  qdrant:
    image: qdrant/qdrant:v1.12.0
    # ...

  redis:
    image: redis:7-alpine

  ai-service:
    build: ./ai-service
    # ...

  vllm:
    image: vllm/vllm-openai:gemma4   # NEW - Gemma 4 전용 이미지
    command: >
      --model google/gemma-4-26B-A4B-it
      --quantization awq
      --max-model-len 32768
      --gpu-memory-utilization 0.90
      --enable-auto-tool-calling
      --enable-expert-parallelism
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]

  backend:
    build: ./backend
    # ...
```

---

## 6. 데이터베이스 스키마

**v1과 동일** — 변경 없음. PostgreSQL 16 + pgvector 0.8 사용.

다만 추가 권장 컬럼:

```sql
-- methods 테이블에 추가
ALTER TABLE methods ADD COLUMN llm_summary TEXT;
ALTER TABLE methods ADD COLUMN llm_summary_updated_at TIMESTAMP;
ALTER TABLE methods ADD COLUMN complexity_score INTEGER;

-- 산출물 평가 추적 (NEW)
CREATE TABLE artifact_evaluations (
    id BIGSERIAL PRIMARY KEY,
    artifact_id BIGINT REFERENCES artifacts(id),
    metric_name VARCHAR(50),       -- faithfulness, relevance 등
    score DECIMAL(3,2),            -- 0.00 ~ 1.00
    evaluator VARCHAR(50),         -- deepeval, ragas, human
    feedback TEXT,
    evaluated_at TIMESTAMP DEFAULT NOW()
);
```

---

## 7. 프롬프트 템플릿 (v2 업데이트)

### 7.1 Thinking 모드 활용 (NEW)

```
<|think|>
당신은 Java/Spring 코드 분석 전문가입니다.
복잡한 호출 흐름은 단계별로 추론하고 답하세요.

[규칙]
1. 코드 컨텍스트만 사용
2. 호출 체인은 명시적으로 추적
3. 의심스러우면 "확실치 않음"이라고 답
4. 추론 과정을 <think></think> 안에 넣고, 최종 답변은 그 뒤에

[참고 코드]
{retrieved_chunks}

[질문]
{user_question}

[답변]
```

### 7.2 Function Calling (NEW)

```python
tools = [
    {
        "type": "function",
        "function": {
            "name": "search_code",
            "description": "코드베이스에서 메서드·클래스 검색",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "type_filter": {"type": "string", "enum": ["method", "class", "field"]}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_call_chain",
            "description": "특정 메서드의 호출 체인 추적",
            "parameters": {
                "type": "object",
                "properties": {
                    "method_fqn": {"type": "string"},
                    "depth": {"type": "integer", "default": 5}
                }
            }
        }
    }
]

# Gemma 4가 자동으로 적절한 도구 호출
response = llm.chat.completions.create(
    model="google/gemma-4-26B-A4B-it",
    messages=[{"role": "user", "content": "createUser의 영향 범위 분석"}],
    tools=tools,
    tool_choice="auto"
)
```

### 7.3 ERD·시퀀스·CRUD 프롬프트는 v1 동일

이 부분은 모델만 바꾸면 그대로 사용 가능.

---

## 8. 비용 산정 (v2 업데이트)

### 8.1 PoC (1~3개월)

| 항목 | v1 비용 | v2 비용 |
|---|---|---|
| 개발 인력 (1명, 3개월) | 3,000만원 | 3,000만원 |
| GPU (RTX 4090 또는 5090) | 300만원 | **300~500만원** |
| 일반 서버 | 200만원 | 200만원 |
| 라이선스·도구 | 100만원 | **150만원** (DeepEval Pro 등) |
| **합계** | 3,600만원 | **3,650~3,850만원** |

큰 변화 없음.

### 8.2 운영 비용

| 항목 | v1 (월) | v2 (월) |
|---|---|---|
| GPU 운영 | 10만원 | 10만원 |
| 서버 | 30만원 | 30만원 |
| 모니터링 | 10만원 | **15만원** (LLM 평가 추가) |
| 인력 | 200만원 | 200만원 |
| **합계** | 250만원 | **255만원** |

### 8.3 클라우드 새 옵션 — Cloud Run + GPU

**v1엔 없던 옵션**:

```
Cloud Run + NVIDIA L4 GPU:
- 시간당 약 $0.65
- 트래픽 없을 때 인스턴스 0
- Gemma 4 E4B 또는 26B A4B 서빙 가능

월 비용 (실제 사용 100시간):
- Cloud Run + GPU: 약 8만원
- 24/7 가동 시: 약 50만원
```

**소규모 팀에겐 Cloud Run이 가장 합리적** 옵션이 됐어요.

---

## 9. 주요 리스크 및 대응 (v2 업데이트)

### 9.1 새로운 리스크

| 리스크 | 영향 | 대응 |
|---|---|---|
| **모델 버전 빠른 변화** | 가이드 chronic 부정확 | 분기별 모델 재평가 |
| **MoE 모델 메모리 폭증 가능** | OOM | `--max-model-len` 보수적 설정 |
| **Function Calling 품질 변동** | 산출물 오류 | 평가 자동화 필수 |
| **Apple Silicon 운영 한계** | 동시 사용자 제한 | 운영은 RTX 5090+ |

### 9.2 사라진 리스크

- ~~"Java로 LLM 통합 어려움"~~ → Spring AI 1.0으로 해결
- ~~"한국어 OCR 품질"~~ → 멀티모달 LLM이 직접 이미지 해석

---

## 10. 다음 단계 체크리스트 (v2)

### 즉시 시작 (이번 주)

- [ ] **Gemma 4 26B A4B 다운로드** (LM Studio 또는 Ollama)
- [ ] M1 Pro 32GB에서 동작 확인
- [ ] Spring Boot 3.4 + **Spring AI 1.0** 셋업
- [ ] vLLM 0.19+ 동작 검증

### 1개월 내

- [ ] Phase 1 완료 (Gemma 4 + vLLM 0.19+ 안정화)
- [ ] Phase 2 착수
- [ ] 첫 PoC: ERD 자동 생성 (256K 컨텍스트 활용)

### 3개월 내

- [ ] Phase 4까지 완료
- [ ] **Agentic RAG 도입 (LangGraph)**
- [ ] DeepEval 자동 평가 통합

### 6개월 내

- [ ] Phase 7 + Phase 8 완료
- [ ] 외부 SI 프로젝트 시범 적용

---

## 11. 참고 자료 (v2 업데이트)

### 핵심 도구·프레임워크

- **Gemma 4**: https://deepmind.google/models/gemma/gemma-4/
- **vLLM 0.19+**: https://docs.vllm.ai/
- **Spring AI 1.0**: https://spring.io/projects/spring-ai
- **LangGraph**: https://langchain-ai.github.io/langgraph/
- **DeepEval**: https://docs.confident-ai.com/
- **RAGAS**: https://docs.ragas.io/
- **Qdrant**: https://qdrant.tech/

### 모델 다운로드

- **Gemma 4 26B A4B**: https://huggingface.co/google/gemma-4-26B-A4B-it
- **Gemma 4 GGUF (Unsloth)**: https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF
- **bge-m3**: https://huggingface.co/BAAI/bge-m3
- **Qwen3-Embedding-8B**: https://huggingface.co/Qwen/Qwen3-Embedding-8B

### 한국 SI 표준 (v1 동일)

- 행정안전부 정보화사업 표준 가이드
- 한국지능정보사회진흥원(NIA)
- 한국정보통신기술협회(TTA)

---

## 12. v1 → v2 마이그레이션 가이드

이미 v1 가이드로 시작하셨다면:

### 즉시 적용 가능한 변경

```bash
# 1. 모델 교체
ollama pull gemma4:26b-a4b  # gemma2:9b 대신

# 2. vLLM 업그레이드
pip install --upgrade "vllm>=0.19.0"

# 3. Spring AI 도입
# build.gradle:
implementation 'org.springframework.ai:spring-ai-openai-spring-boot-starter:1.0.0'
```

### 점진 마이그레이션

- **즉시 (1주)**: 모델만 Gemma 4로 교체 → 즉시 품질·속도 향상
- **단기 (1개월)**: Spring AI 1.0 도입 → Java 코드 정리
- **중기 (3개월)**: LangGraph 기반 Agentic RAG → 복잡 산출물 품질↑
- **장기 (6개월)**: DeepEval 평가 자동화 → 지속적 품질 개선

---

## 마무리

### v1 대비 v2의 핵심 가치

1. **모델 품질 점프** — Gemma 2 9B → Gemma 4 26B A4B (성능·속도 모두↑)
2. **256K 컨텍스트** — 큰 코드베이스 일괄 처리 가능
3. **Function Calling 네이티브** — Agentic RAG 구현 쉬워짐
4. **Spring AI 1.0** — Java 통합이 자연스러워짐
5. **자동 평가** — DeepEval/RAGAS로 품질 정량화

### 변하지 않은 것

- **Java + Python 하이브리드 아키텍처** — 여전히 정답
- **JavaParser + tree-sitter** — 코드 분석 표준
- **Qdrant + bge-m3** — RAG 인프라 표준
- **PostgreSQL 호출 그래프** — 메타데이터 표준
- **17주 로드맵** — 큰 흐름 동일

### 한국 SI 시장 관점

> 4개월 전(1월)과 비교했을 때 — **시장은 빠르게 LLM 도입 단계로 이동 중**입니다.
>
> - 공공 RFP에 LLM 요구사항 폭증
> - "외부 API 안 됨, 자체 호스팅" 요구 명확화
> - Gemma 4 같은 강력한 오픈모델 등장으로 진입 장벽↓
> - **지금이 진입 타이밍** — 1년 후엔 대형 SI들이 자리 잡음

### 핵심 원칙은 그대로

1. **작게 시작** — Gemma 4 E4B나 26B A4B PoC부터
2. **검증하며 진화** — DeepEval로 정량 측정
3. **도메인 특화** — 한국 SI 산출물 양식에 집중

**기술이 1년 만에 이렇게 바뀌었으니, 6개월 후엔 또 새로운 모델·도구가 나올 거예요.** 그래서 **아키텍처 유연성**이 중요해요. 모델은 갈아끼울 수 있게, 인프라는 표준 인터페이스로.

성공을 빕니다.

---

**문서 버전**: v2 (2026년 5월)
**다음 업데이트 예정**: 2026년 11월 (Gemma 5 출시 또는 6개월 후)
