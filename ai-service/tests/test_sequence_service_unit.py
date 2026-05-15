"""W12 sequence_spec service 내부 함수 unit — backend·LLM 미호출.

검증 영역:
- `_participant` / `_method_name` — fqId → display 추출 (D57 ChainEdge 합성 base)
- `_validate_labels` — D57 validate (new participant 차단, Mermaid syntax 제거, max_len)
- `_render_mermaid` — Mermaid sequenceDiagram syntax (resolved 화살표, label suffix)
- `_compose_markdown` — ToC + 코드 블록 + 메타 footer
"""

from __future__ import annotations

from ai_helper_ai.schemas.sequence import (
    ChainEdge,
    GenerationMetadata,
    MessageLabel,
    SingleDiagram,
)
from ai_helper_ai.services.spec import sequence_spec

# ===== _participant / _method_name =====


def test_participant_extracts_type_short_name() -> None:
    assert sequence_spec._participant("com.example.user.UserService.createUser") == "UserService"


def test_participant_handles_constructor_fq_id() -> None:
    # fqId = com.example.user.User.<init>. rsplit(".", 1) → ("com.example.user.User", "<init>").
    # participant = User.
    assert sequence_spec._participant("com.example.user.User.<init>") == "User"


def test_participant_sanitizes_non_word_chars() -> None:
    # 비정상 형식이라도 Mermaid 식별자 안전선. "foo-bar.baz!" 의 rsplit(".", 1) →
    # ("foo-bar", "baz!"), type=foo-bar, last segment(rsplit("."))=foo-bar → sanitize → foo_bar.
    assert sequence_spec._participant("foo-bar.baz!") == "foo_bar"


def test_method_name_returns_last_segment() -> None:
    assert sequence_spec._method_name("com.foo.A.bar") == "bar"
    assert sequence_spec._method_name("com.foo.A.<init>") == "<init>"


# ===== _validate_labels =====


def _make_chain() -> list[ChainEdge]:
    """2 edge chain — UserController.createUser → UserService.createUser → UserRepository.save."""
    return [
        ChainEdge(
            from_fq_id="com.example.user.UserController.createUser",
            to_fq_id="com.example.user.UserService.createUser",
            from_participant="UserController",
            to_participant="UserService",
            method_name="createUser",
            kind="method",
            resolved=True,
        ),
        ChainEdge(
            from_fq_id="com.example.user.UserService.createUser",
            to_fq_id="com.example.user.UserRepository.save",
            from_participant="UserService",
            to_participant="UserRepository",
            method_name="save",
            kind="method",
            resolved=True,
        ),
    ]


def test_validate_labels_accepts_valid_labels() -> None:
    chain = _make_chain()
    raw = [
        {"edge_index": 0, "label": "회원가입 요청"},
        {"edge_index": 1, "label": "사용자 영속화"},
    ]
    valid, fallback = sequence_spec._validate_labels(chain, raw)
    assert fallback == 0
    assert [lab.label for lab in valid] == ["회원가입 요청", "사용자 영속화"]


def test_validate_labels_rejects_out_of_range_index() -> None:
    chain = _make_chain()
    raw = [
        {"edge_index": 0, "label": "OK"},
        {"edge_index": 99, "label": "out of range"},
    ]
    valid, fallback = sequence_spec._validate_labels(chain, raw)
    assert fallback == 1
    assert len(valid) == 1
    assert valid[0].label == "OK"


def test_validate_labels_strips_mermaid_keywords() -> None:
    chain = _make_chain()
    # alt/loop/note 같은 키워드가 섞이면 syntax 깨지므로 제거.
    raw = [{"edge_index": 0, "label": "alt 회원가입 loop"}]
    valid, fallback = sequence_spec._validate_labels(chain, raw)
    assert fallback == 0  # keyword 제거 후 사용 가능
    assert "alt" not in valid[0].label
    assert "loop" not in valid[0].label
    assert "회원가입" in valid[0].label


def test_validate_labels_blocks_new_participant_introduction() -> None:
    """D57 — LLM 이 chain 에 없는 type 이름 (예: UserManager) 도입 시 fallback."""
    chain = _make_chain()
    raw = [{"edge_index": 0, "label": "UserManager 호출"}]  # UserManager 가 chain 밖
    valid, fallback = sequence_spec._validate_labels(chain, raw)
    assert fallback == 1
    assert valid[0].label == ""  # fallback: 라벨 없음


def test_validate_labels_truncates_long_label() -> None:
    chain = _make_chain()
    long_label = "회" * 100  # 100자
    raw = [{"edge_index": 0, "label": long_label}]
    valid, _ = sequence_spec._validate_labels(chain, raw)
    assert len(valid[0].label) <= 30


def test_validate_labels_allows_valid_capital_token() -> None:
    """chain 안의 participant/method 는 capital token 이라도 OK (suspicious 아님)."""
    chain = _make_chain()
    raw = [{"edge_index": 0, "label": "UserService 호출"}]  # UserService 는 chain 안
    valid, fallback = sequence_spec._validate_labels(chain, raw)
    assert fallback == 0


# ===== _render_mermaid =====


def test_render_mermaid_basic_chain() -> None:
    chain = _make_chain()
    labels = [
        MessageLabel(edge_index=0, label="회원가입 요청"),
        MessageLabel(edge_index=1, label="영속화"),
    ]
    mermaid = sequence_spec._render_mermaid(chain, labels)
    assert mermaid.startswith("sequenceDiagram")
    # 참여자 등장 순서 — UserController, UserService, UserRepository (각 from/to 처음 등장 순).
    assert "participant UserController" in mermaid
    assert "participant UserService" in mermaid
    assert "participant UserRepository" in mermaid
    # 화살표 — resolved 는 -->>, 점선 아님
    assert "UserController->>UserService" in mermaid
    assert "[회원가입 요청]" in mermaid
    assert "[영속화]" in mermaid


def test_render_mermaid_unresolved_uses_dashed_arrow() -> None:
    chain = [
        ChainEdge(
            from_fq_id="com.foo.A.caller",
            to_fq_id="?.unknown",
            from_participant="A",
            to_participant="unknown",
            method_name="unknown",
            kind="method",
            resolved=False,
        )
    ]
    mermaid = sequence_spec._render_mermaid(chain, [])
    assert "-->>" in mermaid  # 점선 (unresolved)
    assert "->>" not in mermaid.replace("-->>", "")  # 실선 없음


def test_render_mermaid_handles_empty_chain() -> None:
    mermaid = sequence_spec._render_mermaid([], [])
    assert "sequenceDiagram" in mermaid
    assert "no chain edges" in mermaid


def test_render_mermaid_omits_label_suffix_when_empty() -> None:
    chain = _make_chain()
    # label 없음
    mermaid = sequence_spec._render_mermaid(chain, [])
    # ": method()" 형태, "[" 접미 없음
    assert "createUser()" in mermaid
    assert "[" not in mermaid


# ===== _compose_markdown =====


def test_compose_markdown_includes_toc_and_diagrams() -> None:
    diagrams = [
        SingleDiagram(
            entry_point="com.foo.A.entry1",
            chain=_make_chain(),
            labels=[],
            mermaid="sequenceDiagram\n    A->>B: m()",
            actual_depth=2,
            truncated=False,
        ),
        SingleDiagram(
            entry_point="com.foo.B.entry2",
            chain=[],
            labels=[],
            mermaid="sequenceDiagram\n    %% empty",
            actual_depth=0,
            truncated=True,
        ),
    ]
    meta = GenerationMetadata(
        llm_calls=2,
        backend_calls=3,
        label_total_count=4,
        label_fallback_count=1,
        label_fallback_rate=0.25,
        actual_max_depth=2,
        truncated_count=1,
    )
    md = sequence_spec._compose_markdown(diagrams, meta)

    # ToC
    assert "## 목차" in md
    assert "(#" in md  # anchor 링크

    # 다이어그램 코드 블록
    assert "```mermaid" in md
    assert md.count("```mermaid") == 2  # 다이어그램 2개

    # 메타 footer
    assert "LLM calls: 2" in md
    assert "Backend calls: 3" in md
    assert "1/4" in md  # fallback rate
    assert "Truncated entries: 1/2" in md


def test_compose_markdown_flags_llm_fallback() -> None:
    diagrams = [
        SingleDiagram(
            entry_point="com.foo.A.x",
            chain=_make_chain(),
            labels=[],
            mermaid="sequenceDiagram",
            actual_depth=1,
            truncated=False,
        )
    ]
    meta = GenerationMetadata(llm_fallback_used=True)
    md = sequence_spec._compose_markdown(diagrams, meta)
    assert "LLM fallback used" in md
