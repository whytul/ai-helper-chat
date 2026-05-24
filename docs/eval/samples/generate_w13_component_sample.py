"""컴포넌트 설계서 산출물 sample .docx 생성 — CBD D3 양식 답습.

§ 3.2 D119 vendor (python-docx) + § 3.3 D135 fallback chain 3 (template 없이 코드로) +
§ 3.4 D127 .docx 메타 spec + § 3.6 chip (표지 + heading margin + fallback callout).

CBD D3 양식 위→아래 답습 — page 37~41 spec:
  1. NIA head 2 표 (작성 이력 + 산출물 식별)
  2. 표지 chip 박스 (§ 3.6 D149)
  3. 본문:
     3.1 컴포넌트 구조도 (CBD 영역 1) — Mermaid PNG embed
     3.2 컴포넌트 목록 (CBD 영역 2)
     3.3 컴포넌트 명세 (CBD 영역 3) — 컴포넌트 별 section
     3.4 인터페이스 명세 (CBD 영역 4) — 주요 인터페이스만 (1차 sample)
  4. footer

W13 답습 — domain × layer (W13 D60-a 휴리스틱) 본 sample = 2 domain × 3 layer = 6 컴포넌트.

ERD sample helper 자산 재사용 (DRY).

실행: cd ai-service && uv run python ../docs/eval/samples/generate_w13_component_sample.py
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from generate_w9_erd_sample import (  # noqa: E402
    CHIP_COLORS,
    CHIP_LABEL,
    add_chip_run,
    add_cover_chips,
    add_fallback_callout_if_needed,
    add_footer,
    add_heading_with_margin_chip,
    add_nia_head_tables,
    set_core_properties,
)

from docx import Document  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Cm, Inches, Pt, RGBColor  # noqa: E402


# -------- sample 데이터 정의 (W13 답습 — PetClinic 6 컴포넌트) --------
def build_sample() -> dict:
    return {
        "meta": {
            "title": "컴포넌트 설계서 — User & Order Domain",
            "project_name": "petclinic-demo",
            "subsystem": "core",
            "phase": "설계",
            "author": "박개발",
            "reviewer": "이검수",
            "version": "0.1.0",
            "git_sha": "a3f9c8d",
            "generated_at": datetime(2026, 5, 24, 14, 32),
        },
        "summary": {"high": 5, "med": 1, "low": 0},
        "fallback_used": False,
        "fallback_rate": 0.0,
        # CBD 영역 2 — 컴포넌트 목록 + W13 D60 매트릭스
        # ID 패턴 (CBD 작성 사례 JJ_ERD_040 답습) = {DOMAIN_3CHAR}_{SEQ_3DIGIT}
        # package = com.user / com.order → USR / ORD prefix
        "components": [
            {
                "id": "USR_001",
                "name": "UserController",
                "package": "com.user",
                "domain": "User",
                "layer": "Controller",
                "summary": "사용자 정보 REST API 진입점 (CRUD)",
                "use_case": "UC-USER-01, UC-USER-02",
                "conf": "high",
                "internal_classes": [
                    ("USR_001_IC_01", "UserController",
                     "@RestController + @RequestMapping(\"/api/users\"), HTTP 진입점"),
                ],
                "interface_classes": [
                    ("USR_001_IF_01", "UserApi", "createUser", "Serviced"),
                    ("USR_001_IF_02", "UserApi", "getUserById", "Serviced"),
                    ("USR_001_IF_03", "UserApi", "updateUser", "Serviced"),
                    ("USR_001_IF_04", "UserApi", "deleteUser", "Serviced"),
                ],
            },
            {
                "id": "USR_002",
                "name": "UserService",
                "package": "com.user",
                "domain": "User",
                "layer": "Service",
                "summary": "사용자 도메인 비즈니스 로직",
                "use_case": "UC-USER-01, UC-USER-02",
                "conf": "high",
                "internal_classes": [
                    ("USR_002_IC_01", "UserService",
                     "@Service, 트랜잭션 경계 + 검증 로직"),
                    ("USR_002_IC_02", "UserValidator",
                     "이메일/이름 유효성 검증"),
                ],
                "interface_classes": [
                    ("USR_002_IF_01", "UserApi", "create", "Serviced"),
                    ("USR_002_IF_02", "UserApi", "findById", "Serviced"),
                    ("USR_002_IF_03", "UserRepoApi", "userRepository", "Required"),
                ],
            },
            {
                "id": "USR_003",
                "name": "UserRepository",
                "package": "com.user",
                "domain": "User",
                "layer": "Repository",
                "summary": "User 엔티티 영속화 (Spring Data JPA)",
                "use_case": "UC-USER-01",
                "conf": "high",
                "internal_classes": [
                    ("USR_003_IC_01", "UserRepository",
                     "interface extends JpaRepository<User, Long>"),
                ],
                "interface_classes": [
                    ("USR_003_IF_01", "UserRepoApi", "save", "Serviced"),
                    ("USR_003_IF_02", "UserRepoApi", "findById", "Serviced"),
                    ("USR_003_IF_03", "UserRepoApi", "findByEmail", "Serviced"),
                ],
            },
            {
                "id": "ORD_001",
                "name": "OrderController",
                "package": "com.order",
                "domain": "Order",
                "layer": "Controller",
                "summary": "주문 정보 REST API 진입점",
                "use_case": "UC-ORDER-01, UC-ORDER-02",
                "conf": "high",
                "internal_classes": [
                    ("ORD_001_IC_01", "OrderController",
                     "@RestController + @RequestMapping(\"/api/orders\")"),
                ],
                "interface_classes": [
                    ("ORD_001_IF_01", "OrderApi", "placeOrder", "Serviced"),
                    ("ORD_001_IF_02", "OrderApi", "getOrder", "Serviced"),
                    ("ORD_001_IF_03", "OrderApi", "cancelOrder", "Serviced"),
                ],
            },
            {
                "id": "ORD_002",
                "name": "OrderService",
                "package": "com.order",
                "domain": "Order",
                "layer": "Service",
                "summary": "주문 도메인 비즈니스 로직 (cross-domain: User 참조)",
                "use_case": "UC-ORDER-01, UC-ORDER-02",
                "conf": "med",  # LLM 보강 영역 (description)
                "internal_classes": [
                    ("ORD_002_IC_01", "OrderService",
                     "@Service, 주문 생성/취소 트랜잭션 경계"),
                    ("ORD_002_IC_02", "OrderPolicy",
                     "주문 상태 전이 정책 (PENDING → PAID → CANCELLED)"),
                ],
                "interface_classes": [
                    ("ORD_002_IF_01", "OrderApi", "placeOrder", "Serviced"),
                    ("ORD_002_IF_02", "OrderApi", "cancelOrder", "Serviced"),
                    ("ORD_002_IF_03", "OrderRepoApi", "orderRepository", "Required"),
                    ("ORD_002_IF_04", "UserApi", "userService", "Required"),
                ],
            },
            {
                "id": "ORD_003",
                "name": "OrderRepository",
                "package": "com.order",
                "domain": "Order",
                "layer": "Repository",
                "summary": "주문/장바구니/결제 엔티티 영속화 (4 repo 통합)",
                "use_case": "UC-ORDER-01, UC-ORDER-02",
                "conf": "high",
                "internal_classes": [
                    ("ORD_003_IC_01", "OrderRepository",
                     "interface extends JpaRepository<Order, Long>"),
                    ("ORD_003_IC_02", "CartRepository",
                     "interface extends JpaRepository<Cart, Long>"),
                    ("ORD_003_IC_03", "OrderItemRepository",
                     "interface extends JpaRepository<OrderItem, Long>"),
                    ("ORD_003_IC_04", "PaymentRepository",
                     "interface extends JpaRepository<Payment, Long>"),
                ],
                "interface_classes": [
                    ("ORD_003_IF_01", "OrderRepoApi", "save", "Serviced"),
                    ("ORD_003_IF_02", "OrderRepoApi", "findById", "Serviced"),
                ],
            },
        ],
        # CBD 영역 4 — 인터페이스 명세 (1차 sample = 주요 2개만)
        "interface_specs": [
            {
                "id": "USR_002_IF_01",
                "name": "UserApi",
                "operation": "create",
                "summary": "신규 사용자 등록 (이메일 unique 검증 + 저장)",
                "precondition": "email 형식 유효 + DB 안 동일 email 없음",
                "postcondition": "User 영속화 완료, id 발급, created_at 박힘",
                "params": "CreateUserRequest{email: String, name: String}",
                "return": "User {id, email, name, created_at}",
            },
            {
                "id": "ORD_002_IF_01",
                "name": "OrderApi",
                "operation": "placeOrder",
                "summary": "주문 생성 (User 검증 + 재고 확인 + 주문 영속화)",
                "precondition": "user_id 존재 + 주문 항목 1개 이상 + 재고 충분",
                "postcondition": "Order(status=PENDING) 영속화, OrderItem N개 영속화, 결제 대기 상태",
                "params": "PlaceOrderRequest{user_id: Long, items: List<OrderItemRequest>}",
                "return": "Order {id, user_id, total_amount, status=PENDING}",
            },
        ],
    }


# -------- 영역 2: 컴포넌트 목록 표 --------
def add_component_list_table(doc, components: list[dict]) -> None:
    headers = ["컴포넌트 ID", "컴포넌트명", "개요", "관련 유스케이스 ID"]
    tbl = doc.add_table(rows=len(components) + 1, cols=len(headers))
    tbl.style = "Light Grid Accent 1"
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    for row_idx, comp in enumerate(components, start=1):
        vals = [comp["id"], comp["name"], comp["summary"], comp["use_case"]]
        for i, v in enumerate(vals):
            cell = tbl.rows[row_idx].cells[i]
            cell.text = str(v)
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(9)


# -------- 영역 3: 컴포넌트 명세 (컴포넌트 별 section) --------
def add_component_spec_section(doc, comp: dict) -> None:
    # entity heading + margin chip
    add_heading_with_margin_chip(
        doc, f"{comp['name']}  ({comp['id']})", level=3, conf=comp["conf"]
    )

    # header 표 — 컴포넌트 ID / 컴포넌트명 / package / 컴포넌트 개요
    h_tbl = doc.add_table(rows=4, cols=2)
    h_tbl.style = "Light Grid Accent 1"
    header_data = [
        ("컴포넌트 ID", comp["id"]),
        ("컴포넌트명", comp["name"]),
        ("package", comp.get("package", "")),
        ("컴포넌트 개요", comp["summary"]),
    ]
    for row_idx, (label, val) in enumerate(header_data):
        h_tbl.rows[row_idx].cells[0].text = label
        h_tbl.rows[row_idx].cells[1].text = str(val)
        for cell_idx, cell in enumerate(h_tbl.rows[row_idx].cells):
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(9)
                if cell_idx == 0:
                    run.bold = True
    doc.add_paragraph()

    # 내부 클래스 표
    para = doc.add_paragraph()
    para.add_run("내부 클래스").bold = True
    ic_headers = ["ID", "클래스명", "설명"]
    ic_tbl = doc.add_table(rows=len(comp["internal_classes"]) + 1, cols=len(ic_headers))
    ic_tbl.style = "Light Grid Accent 1"
    for i, h in enumerate(ic_headers):
        cell = ic_tbl.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    for row_idx, ic in enumerate(comp["internal_classes"], start=1):
        for i, val in enumerate(ic):
            cell = ic_tbl.rows[row_idx].cells[i]
            cell.text = str(val)
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(9)
    doc.add_paragraph()

    # 인터페이스 클래스 표
    para = doc.add_paragraph()
    para.add_run("인터페이스 클래스").bold = True
    if_headers = ["ID", "인터페이스명", "오퍼레이션명", "구분"]
    if_tbl = doc.add_table(rows=len(comp["interface_classes"]) + 1, cols=len(if_headers))
    if_tbl.style = "Light Grid Accent 1"
    for i, h in enumerate(if_headers):
        cell = if_tbl.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    for row_idx, ifc in enumerate(comp["interface_classes"], start=1):
        for i, val in enumerate(ifc):
            cell = if_tbl.rows[row_idx].cells[i]
            cell.text = str(val)
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(9)
                # Serviced/Required 강조
                if i == 3:
                    if val == "Serviced":
                        run.font.color.rgb = RGBColor(0x15, 0x80, 0x3D)
                    elif val == "Required":
                        run.font.color.rgb = RGBColor(0xB4, 0x53, 0x09)
                    run.bold = True

    doc.add_paragraph()


# -------- 영역 4: 인터페이스 명세 --------
def add_interface_spec_section(doc, ifs: dict) -> None:
    add_heading_with_margin_chip(
        doc, f"{ifs['name']}.{ifs['operation']}  ({ifs['id']})",
        level=3, conf="high",
    )

    tbl = doc.add_table(rows=7, cols=2)
    tbl.style = "Light Grid Accent 1"
    rows = [
        ("인터페이스 ID", ifs["id"]),
        ("인터페이스명", ifs["name"]),
        ("오퍼레이션명", ifs["operation"]),
        ("오퍼레이션 개요", ifs["summary"]),
        ("사전조건", ifs["precondition"]),
        ("사후조건", ifs["postcondition"]),
        ("파라미터", ifs["params"]),
    ]
    for row_idx, (label, val) in enumerate(rows):
        tbl.rows[row_idx].cells[0].text = label
        tbl.rows[row_idx].cells[1].text = str(val)
        for cell_idx, cell in enumerate(tbl.rows[row_idx].cells):
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(9)
                if cell_idx == 0:
                    run.bold = True

    # 반환값 (별 row — 8 row 박혀야 = 위 7 + 반환값 1)
    # (단순화 위해 위 7 row 만 박힘, 반환값 = 7번째 row 다음 별 표 박을 수도 — 본 sample 단순)
    rv_tbl = doc.add_table(rows=1, cols=2)
    rv_tbl.style = "Light Grid Accent 1"
    rv_tbl.rows[0].cells[0].text = "반환값"
    rv_tbl.rows[0].cells[1].text = ifs["return"]
    for cell_idx, cell in enumerate(rv_tbl.rows[0].cells):
        for run in cell.paragraphs[0].runs:
            run.font.size = Pt(9)
            if cell_idx == 0:
                run.bold = True

    doc.add_paragraph()


def build_docx(sample: dict, output_path: Path, png_path: Path) -> None:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Malgun Gothic"
    style.font.size = Pt(10.5)

    meta = sample["meta"]
    set_core_properties(doc, meta)

    # === 표지 page ===
    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_para.add_run(meta["title"])
    title_run.font.size = Pt(24)
    title_run.font.bold = True

    doc.add_paragraph()
    doc.add_paragraph()

    add_nia_head_tables(doc, meta)
    doc.add_paragraph()
    add_cover_chips(doc, sample["summary"], sample["fallback_rate"])
    doc.add_page_break()

    # === 본문 ===
    add_fallback_callout_if_needed(doc, sample["fallback_used"])

    # 1. 컴포넌트 구조도 (CBD 영역 1) — Mermaid PNG embed
    add_heading_with_margin_chip(doc, "1. 컴포넌트 구조도", level=2, conf="high")
    intro = doc.add_paragraph(
        "domain × layer 매트릭스 (W13 D60-a 휴리스틱 — package prefix). "
        "실선 = 같은 domain 내 호출, 점선 = cross-domain 호출."
    )
    doc.add_paragraph()
    if png_path.exists():
        pic_para = doc.add_paragraph()
        pic_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pic_para.add_run().add_picture(str(png_path), width=Inches(6.0))
        cap_para = doc.add_paragraph()
        cap_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap_run = cap_para.add_run("컴포넌트 ID: PETCLINIC_COMP_001 · 컴포넌트명: User & Order Domain")
        cap_run.font.size = Pt(9)
        cap_run.font.color.rgb = RGBColor(0x71, 0x71, 0x7A)
        cap_run.italic = True
    doc.add_paragraph()

    # 2. 컴포넌트 목록 (CBD 영역 2)
    add_heading_with_margin_chip(doc, "2. 컴포넌트 목록", level=2, conf="high")
    add_component_list_table(doc, sample["components"])
    doc.add_paragraph()

    # 3. 컴포넌트 명세 (CBD 영역 3)
    add_heading_with_margin_chip(doc, "3. 컴포넌트 명세", level=2, conf="high")
    intro = doc.add_paragraph("각 컴포넌트 별 header + 내부 클래스 + 인터페이스 클래스 spec")
    doc.add_paragraph()
    for comp in sample["components"]:
        add_component_spec_section(doc, comp)

    # 4. 인터페이스 명세 (CBD 영역 4)
    add_heading_with_margin_chip(doc, "4. 인터페이스 명세", level=2, conf="high")
    intro = doc.add_paragraph(
        "주요 인터페이스만 박힘 (1차 sample). 운영 진입 시 풀세트 N 인터페이스 박힘 — "
        "오퍼레이션 별 사전조건/사후조건/파라미터/반환값 명세."
    )
    doc.add_paragraph()
    for ifs in sample["interface_specs"]:
        add_interface_spec_section(doc, ifs)

    add_footer(doc, meta, sample["summary"])
    doc.save(output_path)
    print(f"wrote {output_path} ({output_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    samples_dir = Path(__file__).parent
    png_path = samples_dir / "w13_component.png"
    if not png_path.exists():
        raise SystemExit(f"missing PNG: {png_path}")

    output = samples_dir / "W13_COMPONENT_sample.docx"
    sample = build_sample()
    build_docx(sample, output, png_path)

    # fallback 케이스
    sample_fb = build_sample()
    sample_fb["fallback_used"] = True
    sample_fb["fallback_rate"] = 0.125
    sample_fb["summary"] = {"high": 3, "med": 2, "low": 1}
    sample_fb["components"][4]["conf"] = "low"  # OrderService → fallback
    sample_fb["components"][5]["conf"] = "med"
    output_fb = samples_dir / "W13_COMPONENT_sample_fallback.docx"
    build_docx(sample_fb, output_fb, png_path)
