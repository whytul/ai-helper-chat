"""W13 component_spec service 내부 함수 unit — backend·LLM 미호출.

검증 영역:
- `_extract_class_info` — 정규식 파싱 (annotation/package/class name/interface)
- `_extract_domain` — package prefix 휴리스틱
- `_resolve_layer` — annotation + suffix fallback
- `_aggregate_components` / `_aggregate_dependencies` — self-edge 제외, unresolved 무시
- `_validate_descriptions` — max_length / 명사구 / unknown id 차단
- `_render_mermaid` — graph LR + subgraph + 점선 cross-domain
"""

from __future__ import annotations

from ai_helper_ai.schemas.component import Component, DependencyEdge, GenerationMetadata
from ai_helper_ai.services.spec import component_spec


# ===== _extract_class_info =====


def test_extract_class_info_basic_class() -> None:
    src = """
    package com.example.user;
    public class UserService {
        public void doIt() {}
    }
    """
    fq_id, name, anns, is_iface = component_spec._extract_class_info(src)
    assert fq_id == "com.example.user.UserService"
    assert name == "UserService"
    assert anns == set()
    assert is_iface is False


def test_extract_class_info_picks_up_annotation() -> None:
    src = """
    package com.example.user;

    @RestController
    public class UserController {}
    """
    fq_id, name, anns, is_iface = component_spec._extract_class_info(src)
    assert "RestController" in anns
    assert name == "UserController"


def test_extract_class_info_interface_flagged() -> None:
    src = """
    package com.example.user;
    public interface UserRepository {
        Object save(Object o);
    }
    """
    fq_id, name, anns, is_iface = component_spec._extract_class_info(src)
    assert is_iface is True
    assert name == "UserRepository"


def test_extract_class_info_missing_top_level_returns_none() -> None:
    src = "// only a comment"
    fq_id, name, anns, is_iface = component_spec._extract_class_info(src)
    assert fq_id is None
    assert name is None


# ===== _extract_domain =====


def test_extract_domain_com_example_prefix() -> None:
    assert component_spec._extract_domain("com.example.user.UserService") == "user"
    assert component_spec._extract_domain("com.example.order.OrderController") == "order"
    assert component_spec._extract_domain("com.example.notification.EmailService") == "notification"


def test_extract_domain_other_prefix_falls_back_to_second_segment() -> None:
    assert component_spec._extract_domain("org.acme.foo.Bar") == "acme"


def test_extract_domain_unknown_when_too_short() -> None:
    assert component_spec._extract_domain("Foo") == "unknown"


# ===== _resolve_layer =====


def test_resolve_layer_annotation_priority() -> None:
    # @Service annotation 이 클래스명 suffix 보다 우선.
    assert (
        component_spec._resolve_layer("UserHelper", {"Service"}, False) == "Service"
    )


def test_resolve_layer_controller_annotations() -> None:
    assert (
        component_spec._resolve_layer("X", {"RestController"}, False) == "Controller"
    )
    assert component_spec._resolve_layer("X", {"Controller"}, False) == "Controller"


def test_resolve_layer_suffix_fallback() -> None:
    assert (
        component_spec._resolve_layer("UserController", set(), False) == "Controller"
    )
    assert component_spec._resolve_layer("UserService", set(), False) == "Service"
    assert component_spec._resolve_layer("UserServiceImpl", set(), False) == "Service"
    assert (
        component_spec._resolve_layer("UserRepository", set(), False) == "Repository"
    )
    assert component_spec._resolve_layer("UserMapper", set(), False) == "Repository"
    assert component_spec._resolve_layer("UserDao", set(), False) == "Repository"


def test_resolve_layer_interface_without_suffix_is_repository() -> None:
    # Spring Data 관용 — interface + 모호한 이름 → Repository.
    assert component_spec._resolve_layer("UserApi", set(), True) == "Repository"


def test_resolve_layer_dto_not_misclassified_as_repository() -> None:
    # interface UserDto — Dto 는 데이터 객체, Repository 아님.
    assert component_spec._resolve_layer("UserDto", set(), True) == "Other"


def test_resolve_layer_entity_annotation() -> None:
    assert component_spec._resolve_layer("User", {"Entity"}, False) == "Entity"


def test_resolve_layer_unknown_falls_back_to_other() -> None:
    assert component_spec._resolve_layer("UserValidator", set(), False) == "Other"


# ===== _aggregate_components =====


def test_aggregate_components_groups_by_domain_layer() -> None:
    class_to_info = {
        "com.example.user.UserController": ("user", "Controller", "UserController"),
        "com.example.user.UserService": ("user", "Service", "UserService"),
        "com.example.user.UserAuthService": ("user", "Service", "UserAuthService"),  # 같은 cell
        "com.example.order.OrderService": ("order", "Service", "OrderService"),
    }
    comps = component_spec._aggregate_components(class_to_info)

    by_id = {c.id: c for c in comps}
    assert "User.Controller" in by_id
    assert "User.Service" in by_id
    assert "Order.Service" in by_id

    # 같은 (user, Service) cell 의 2 클래스 묶음
    assert len(by_id["User.Service"].classes) == 2
    assert "com.example.user.UserService" in by_id["User.Service"].classes
    assert "com.example.user.UserAuthService" in by_id["User.Service"].classes


# ===== _aggregate_dependencies =====


def test_aggregate_dependencies_filters_unresolved_and_self_edge() -> None:
    class_to_info = {
        "com.example.user.UserController": ("user", "Controller", "UserController"),
        "com.example.user.UserService": ("user", "Service", "UserService"),
    }
    edges = [
        # resolved cross-component
        {
            "callerFqId": "com.example.user.UserController.createUser",
            "calleeFqId": "com.example.user.UserService.createUser",
            "resolved": True,
            "kind": "method",
        },
        # self-edge (같은 컴포넌트 내부)
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "com.example.user.UserService.helper",
            "resolved": True,
            "kind": "method",
        },
        # unresolved
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "?.UserRepository.save",
            "resolved": False,
            "kind": "method",
        },
        # source set 밖 (class_to_info 에 없음)
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "java.lang.String.length",
            "resolved": True,
            "kind": "method",
        },
    ]
    deps, unresolved = component_spec._aggregate_dependencies(edges, class_to_info)

    # 1 dependency 만 (cross-component, resolved, in-source-set)
    assert len(deps) == 1
    assert deps[0].from_component == "User.Controller"
    assert deps[0].to_component == "User.Service"
    assert deps[0].cross_domain is False
    assert unresolved == 1


def test_aggregate_dependencies_detects_cross_domain() -> None:
    class_to_info = {
        "com.example.order.OrderService": ("order", "Service", "OrderService"),
        "com.example.user.UserService": ("user", "Service", "UserService"),
    }
    edges = [
        {
            "callerFqId": "com.example.order.OrderService.createOrder",
            "calleeFqId": "com.example.user.UserService.findByEmail",
            "resolved": True,
            "kind": "method",
        }
    ]
    deps, _ = component_spec._aggregate_dependencies(edges, class_to_info)
    assert len(deps) == 1
    assert deps[0].cross_domain is True


def test_aggregate_dependencies_counts_repeated_method_calls() -> None:
    """같은 component 쌍의 method-level edge 여러 개 → edge_count 합산."""
    class_to_info = {
        "com.example.user.UserController": ("user", "Controller", "UserController"),
        "com.example.user.UserService": ("user", "Service", "UserService"),
    }
    edges = [
        {
            "callerFqId": "com.example.user.UserController.createUser",
            "calleeFqId": "com.example.user.UserService.createUser",
            "resolved": True,
            "kind": "method",
        },
        {
            "callerFqId": "com.example.user.UserController.getUser",
            "calleeFqId": "com.example.user.UserService.findById",
            "resolved": True,
            "kind": "method",
        },
    ]
    deps, _ = component_spec._aggregate_dependencies(edges, class_to_info)
    assert len(deps) == 1
    assert deps[0].edge_count == 2


# ===== _validate_descriptions =====


def _make_components() -> list[Component]:
    return [
        Component(id="User.Controller", domain="user", layer="Controller", classes=["X"]),
        Component(id="User.Service", domain="user", layer="Service", classes=["Y"]),
    ]


def test_validate_descriptions_accepts_valid() -> None:
    comps = _make_components()
    raw = [
        {"component_id": "User.Controller", "description": "사용자 REST API 진입점"},
        {"component_id": "User.Service", "description": "사용자 비즈니스 로직"},
    ]
    result, fallback = component_spec._validate_descriptions(comps, raw)
    assert fallback == 0
    assert result["User.Controller"] == "사용자 REST API 진입점"


def test_validate_descriptions_rejects_unknown_id() -> None:
    comps = _make_components()
    raw = [{"component_id": "Unknown.X", "description": "..."}]
    result, fallback = component_spec._validate_descriptions(comps, raw)
    assert fallback == 1
    assert result == {}


def test_validate_descriptions_rejects_empty() -> None:
    comps = _make_components()
    raw = [{"component_id": "User.Controller", "description": ""}]
    _, fallback = component_spec._validate_descriptions(comps, raw)
    assert fallback == 1


def test_validate_descriptions_rejects_verb_form() -> None:
    """동사 종결 '~한다', '~이다' 차단 (명사구 강제)."""
    comps = _make_components()
    raw = [{"component_id": "User.Controller", "description": "사용자를 처리한다"}]
    _, fallback = component_spec._validate_descriptions(comps, raw)
    assert fallback == 1


def test_validate_descriptions_truncates_long() -> None:
    comps = _make_components()
    long_desc = "가" * 100
    raw = [{"component_id": "User.Controller", "description": long_desc}]
    _, fallback = component_spec._validate_descriptions(comps, raw)
    assert fallback == 1


# ===== _render_mermaid =====


def test_render_mermaid_basic_structure() -> None:
    comps = [
        Component(id="User.Controller", domain="user", layer="Controller", classes=["X"]),
        Component(id="User.Service", domain="user", layer="Service", classes=["Y"]),
    ]
    deps = [
        DependencyEdge(
            from_component="User.Controller",
            to_component="User.Service",
            cross_domain=False,
            edge_count=1,
        )
    ]
    mermaid = component_spec._render_mermaid(comps, deps)
    assert mermaid.startswith("graph LR")
    assert "subgraph user" in mermaid
    assert "User_Controller[User.Controller]" in mermaid
    assert "User_Controller --> User_Service" in mermaid


def test_render_mermaid_cross_domain_uses_dashed_arrow() -> None:
    comps = [
        Component(id="Order.Service", domain="order", layer="Service", classes=["A"]),
        Component(id="User.Service", domain="user", layer="Service", classes=["B"]),
    ]
    deps = [
        DependencyEdge(
            from_component="Order.Service",
            to_component="User.Service",
            cross_domain=True,
            edge_count=1,
        )
    ]
    mermaid = component_spec._render_mermaid(comps, deps)
    assert "-.->|cross|" in mermaid
    assert "Order_Service" in mermaid
    assert "User_Service" in mermaid


def test_render_mermaid_handles_empty_components() -> None:
    mermaid = component_spec._render_mermaid([], [])
    assert "graph LR" in mermaid
    assert "no components" in mermaid


# ===== _component_id / _fq_to_type =====


def test_component_id_capitalize_domain() -> None:
    assert component_spec._component_id("user", "Controller") == "User.Controller"
    assert component_spec._component_id("order", "Service") == "Order.Service"


def test_fq_to_type_strips_last_segment() -> None:
    assert (
        component_spec._fq_to_type("com.example.user.UserService.createUser")
        == "com.example.user.UserService"
    )
    assert component_spec._fq_to_type("Foo.bar") == "Foo"
