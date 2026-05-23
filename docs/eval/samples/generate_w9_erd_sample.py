"""W9 ERD 산출물 sample .docx 생성.

§ 3.2 D119 vendor (python-docx) + § 3.3 D135 fallback chain 3 (template 없이 코드로) +
§ 3.4 D124~D127 메타 (표지·footer·core_properties) +
§ 3.6 D144~D151 검수 chip (표지 chip 박스 + heading margin chip + fallback callout).

NIA W9_ERD.docx template 미작성 상태 — 본 sample 은 fallback chain (3) 으로 박음.
template 박힌 후 fallback chain (1) endpoint template load 로 자연 전환.

실행: cd ai-service && uv run python ../docs/eval/samples/generate_w9_erd_sample.py
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Cm, Inches, Pt, RGBColor


# -------- § 3.6 D146 chip 색 --------
CHIP_COLORS = {
    "high": RGBColor(0x15, 0x80, 0x3D),  # green-700
    "med":  RGBColor(0xB4, 0x53, 0x09),  # amber-700
    "low":  RGBColor(0xB9, 0x1C, 0x1C),  # red-700
}
CHIP_BG = {
    "high": "DCFCE7",  # green-100
    "med":  "FEF3C7",  # amber-100
    "low":  "FEE2E2",  # red-100
}
CHIP_LABEL = {"high": "HIGH", "med": "MED", "low": "LOW"}


# -------- § 3.4 D127 .docx 메타 spec --------
def set_core_properties(doc: Document, meta: dict) -> None:
    """MS Word 속성 패널 노출 — § 3.4 D127."""
    cp = doc.core_properties
    cp.title = meta["title"]
    cp.author = meta["author"]
    cp.subject = meta["project_name"]
    cp.comments = f"version={meta['version']} git={meta['git_sha']}"
    cp.created = meta["generated_at"]


def shade_cell(cell, hex_color: str) -> None:
    """python-docx 의 cell shading helper (raw xml)."""
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def add_chip_run(paragraph, conf: str) -> None:
    """§ 3.6 D146/D148 — heading 옆 또는 inline chip (텍스트만, 색)."""
    run = paragraph.add_run(f"  [{CHIP_LABEL[conf]}]")
    run.font.color.rgb = CHIP_COLORS[conf]
    run.font.size = Pt(9)
    run.font.bold = True


def add_heading_with_margin_chip(doc, text: str, level: int, conf: str | None) -> None:
    """§ 3.6 D148 — heading + 우측 tab 정렬 margin chip."""
    para = doc.add_heading(text, level=level)
    if conf is None:
        return
    # tab right-align (axis 5 (B) margin 줄 끝)
    para.paragraph_format.tab_stops.add_tab_stop(
        Inches(6.0), alignment=WD_TAB_ALIGNMENT.RIGHT
    )
    tab_run = para.add_run("\t")
    add_chip_run(para, conf)


# -------- § 3.4 D124 footer 자동 메타 --------
def add_footer(doc, meta: dict, summary: dict) -> None:
    """§ 3.4 D127 footer — 왼쪽 git_sha+version · 가운데 페이지번호 · 오른쪽 timestamp."""
    section = doc.sections[0]
    footer = section.footer
    para = footer.paragraphs[0]
    para.paragraph_format.tab_stops.add_tab_stop(
        Inches(3.25), alignment=WD_TAB_ALIGNMENT.CENTER
    )
    para.paragraph_format.tab_stops.add_tab_stop(
        Inches(6.5), alignment=WD_TAB_ALIGNMENT.RIGHT
    )
    # left
    run_l = para.add_run(f"v{meta['version']} · git {meta['git_sha']}")
    run_l.font.size = Pt(8)
    run_l.font.color.rgb = RGBColor(0x71, 0x71, 0x7A)
    # center (page number)
    para.add_run("\t")
    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.text = "PAGE"
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "end")
    run_c = para.add_run()
    run_c._r.append(fldChar1)
    run_c._r.append(instrText)
    run_c._r.append(fldChar2)
    run_c.font.size = Pt(8)
    run_c.font.color.rgb = RGBColor(0x71, 0x71, 0x7A)
    # right
    para.add_run("\t")
    run_r = para.add_run(meta["generated_at"].strftime("%Y-%m-%d %H:%M"))
    run_r.font.size = Pt(8)
    run_r.font.color.rgb = RGBColor(0x71, 0x71, 0x7A)


# -------- § 3.3 D131 NIA head 2 표 --------
def add_nia_head_tables(doc, meta: dict) -> None:
    """D135 fallback chain (3) — template 없이 코드로 head 2 표 inject.

    head 1 = 이력 표 (작성일·작성자·검수자·버전·변경 사유)
    head 2 = 산출물 식별 표 (시스템명·서브시스템명·단계·산출물명·작성일·버전)
    """
    # head 1 — 이력
    doc.add_paragraph().add_run("작성 이력").bold = True
    tbl1 = doc.add_table(rows=2, cols=5)
    tbl1.style = "Light Grid Accent 1"
    hdr = ["작성일", "작성자", "검수자", "버전", "변경 사유"]
    for i, h in enumerate(hdr):
        cell = tbl1.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    body = [
        meta["generated_at"].strftime("%Y-%m-%d"),
        meta["author"],
        meta["reviewer"],
        f"v{meta['version']}",
        "최초 작성",
    ]
    for i, b in enumerate(body):
        cell = tbl1.rows[1].cells[i]
        cell.text = b
        for run in cell.paragraphs[0].runs:
            run.font.size = Pt(9)

    doc.add_paragraph()

    # head 2 — 산출물 식별
    doc.add_paragraph().add_run("산출물 식별").bold = True
    tbl2 = doc.add_table(rows=2, cols=6)
    tbl2.style = "Light Grid Accent 1"
    hdr2 = ["시스템명", "서브시스템명", "단계", "산출물명", "작성일", "버전"]
    for i, h in enumerate(hdr2):
        cell = tbl2.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    body2 = [
        meta["project_name"],
        meta["subsystem"],
        meta["phase"],
        meta["title"],
        meta["generated_at"].strftime("%Y-%m-%d"),
        f"v{meta['version']}",
    ]
    for i, b in enumerate(body2):
        cell = tbl2.rows[1].cells[i]
        cell.text = b
        for run in cell.paragraphs[0].runs:
            run.font.size = Pt(9)


# -------- § 3.6 D149 표지 chip 박스 --------
def add_cover_chips(doc, summary: dict, fallback_rate: float) -> None:
    """§ 3.6 D149 — 표지 상단 큰 chip 박스 (4 chip — HIGH·MED·LOW·fallback)."""
    doc.add_paragraph()
    label_para = doc.add_paragraph()
    label_run = label_para.add_run("검수 신호")
    label_run.font.size = Pt(9)
    label_run.font.color.rgb = RGBColor(0x71, 0x71, 0x7A)
    label_run.bold = True

    tbl = doc.add_table(rows=1, cols=4)
    for i, (conf, count) in enumerate(
        [("high", summary["high"]), ("med", summary["med"]), ("low", summary["low"])]
    ):
        cell = tbl.rows[0].cells[i]
        cell.text = f"{CHIP_LABEL[conf]}  {count}"
        shade_cell(cell, CHIP_BG[conf])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        for para in cell.paragraphs:
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in para.runs:
                run.font.size = Pt(12)
                run.font.bold = True
                run.font.color.rgb = CHIP_COLORS[conf]
    # fallback chip
    cell = tbl.rows[0].cells[3]
    cell.text = f"fallback  {int(fallback_rate * 100)}%"
    shade_cell(cell, "F4F4F5")  # zinc-100
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    for para in cell.paragraphs:
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in para.runs:
            run.font.size = Pt(12)
            run.font.bold = True
            run.font.color.rgb = RGBColor(0x52, 0x52, 0x5B)


# -------- § 3.6 D150 fallback callout (조건부) --------
def add_fallback_callout_if_needed(doc, fallback_used: bool) -> None:
    if not fallback_used:
        return
    para = doc.add_paragraph()
    para.paragraph_format.left_indent = Cm(0.3)
    # border + amber background — paragraph border 박음 (raw xml)
    p_pr = para._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "24")
    left.set(qn("w:color"), "F59E0B")  # amber-500
    pBdr.append(left)
    p_pr.append(pBdr)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), "FEF3C7")  # amber-100
    p_pr.append(shd)

    run_icon = para.add_run("⚠  ")
    run_icon.font.size = Pt(11)
    run_icon.font.color.rgb = RGBColor(0xB4, 0x53, 0x09)
    run_icon.bold = True

    run_title = para.add_run("LLM fallback 발생")
    run_title.font.bold = True
    run_title.font.color.rgb = RGBColor(0xB4, 0x53, 0x09)

    para.add_run("\n").font.size = Pt(4)
    run_body = para.add_run(
        "정형 truth 만 사용 — 정형 vs LLM 모순으로 LLM 응답 폐기됨. "
        "우선 검수 대상: 본문의 LOW chip 박힌 section."
    )
    run_body.font.size = Pt(10)
    run_body.font.color.rgb = RGBColor(0xB4, 0x53, 0x09)


# -------- 본문 ERD sample 데이터 --------
def build_sample() -> dict:
    return {
        "meta": {
            "title": "ERD — User Domain",
            "project_name": "petclinic-demo",
            "subsystem": "user",
            "phase": "설계",
            "author": "박개발",
            "reviewer": "이검수",
            "version": "0.1.0",
            "git_sha": "a3f9c8d",
            "generated_at": datetime(2026, 5, 24, 14, 32),
        },
        "summary": {"high": 4, "med": 2, "low": 0},
        "fallback_used": False,
        "fallback_rate": 0.0,
        "sections": [
            {
                "heading": "1. 개요",
                "level": 2,
                "conf": "high",  # 정형 entity count
                "paragraphs": [
                    "본 ERD 는 User Domain 의 entity 관계를 정의합니다. "
                    "5 entity / 4 relationship."
                ],
            },
            {
                "heading": "2. 전체 ERD",
                "level": 2,
                "conf": "high",
                "paragraphs": [],
                # § 3.2 D120 spec — production = UI mermaid.js → Canvas → PNG → base64 → python-docx
                # 본 sample = mermaid-cli + system Chrome 1회성 렌더 결과 PNG embed
                "image_path": "w9_erd.png",
                "image_caption": "ERD ID: PETCLINIC_ERD_001 · ERD 명: User Domain",
            },
            {
                "heading": "3. Entity 상세",
                "level": 2,
                "conf": "high",
                "paragraphs": [],
            },
            {
                "heading": "3.1 User",
                "level": 3,
                "conf": "high",  # @Entity AST
                "paragraphs": ["사용자 정보를 저장하는 메인 entity 입니다."],
                "desc_conf": "med",
                "columns": [
                    ("id", "Long", "PK"),
                    ("email", "String", "unique, NOT NULL"),
                    ("name", "String", "사용자 이름"),
                    ("created_at", "LocalDateTime", "생성 시각"),
                ],
            },
            {
                "heading": "3.2 Order",
                "level": 3,
                "conf": "high",
                "paragraphs": ["주문 정보를 저장합니다. User 와 N:1 관계."],
                "desc_conf": "med",
                "columns": [
                    ("id", "Long", "PK"),
                    ("user_id", "Long", "FK → User.id"),
                    ("total_amount", "BigDecimal", "주문 합계"),
                    ("status", "OrderStatus", "PENDING / PAID / CANCELLED"),
                ],
            },
            {
                "heading": "4. 관계",
                "level": 2,
                "conf": "high",
                "paragraphs": [],
                "rows": [
                    ("User → Order", "1:N", "places", "사용자가 주문 생성"),
                    ("User → Cart", "1:N", "owns", "사용자별 장바구니"),
                    ("Order → OrderItem", "1:N", "contains", "주문 내 항목"),
                    ("Order → Payment", "1:1", "settles", "1 주문 = 1 결제"),
                ],
            },
        ],
    }


def add_column_table(doc, columns: list[tuple]) -> None:
    tbl = doc.add_table(rows=len(columns) + 1, cols=3)
    tbl.style = "Light Grid Accent 1"
    hdr = ["컬럼", "타입", "비고"]
    for i, h in enumerate(hdr):
        cell = tbl.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    for r, (col, typ, note) in enumerate(columns, start=1):
        for c, val in enumerate([col, typ, note]):
            cell = tbl.rows[r].cells[c]
            cell.text = val
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(9)


def add_rel_table(doc, rows: list[tuple]) -> None:
    tbl = doc.add_table(rows=len(rows) + 1, cols=4)
    tbl.style = "Light Grid Accent 1"
    hdr = ["관계", "Cardinality", "verb", "설명"]
    for i, h in enumerate(hdr):
        cell = tbl.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    for r, row in enumerate(rows, start=1):
        for c, val in enumerate(row):
            cell = tbl.rows[r].cells[c]
            cell.text = val
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(9)


def build_docx(sample: dict, output_path: Path) -> None:
    doc = Document()

    # 기본 스타일 — Inter / JetBrains Mono 미보장 환경 fallback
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

    # NIA head 2 표 (§ 3.3 D131)
    add_nia_head_tables(doc, meta)

    doc.add_paragraph()

    # 표지 chip 박스 (§ 3.6 D149)
    add_cover_chips(doc, sample["summary"], sample["fallback_rate"])

    # 페이지 break
    doc.add_page_break()

    # === 본문 ===
    # fallback callout (조건부, § 3.6 D150)
    add_fallback_callout_if_needed(doc, sample["fallback_used"])

    for section in sample["sections"]:
        add_heading_with_margin_chip(
            doc, section["heading"], section["level"], section["conf"]
        )
        # description (LLM 보강 영역) — § 3.6 D145 confidence MED
        if section.get("paragraphs"):
            for p in section["paragraphs"]:
                if p == "":
                    doc.add_paragraph()
                    continue
                para = doc.add_paragraph()
                run = para.add_run(p)
                # description 단락 끝에 inline chip (axis 5 (B) margin 변형 — paragraph 끝)
                if section.get("desc_conf") and p == section["paragraphs"][0]:
                    add_chip_run(para, section["desc_conf"])
        # image embed (§ 3.2 D120 — mermaid PNG)
        if section.get("image_path"):
            img_path = Path(__file__).parent / section["image_path"]
            if img_path.exists():
                pic_para = doc.add_paragraph()
                pic_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                pic_para.add_run().add_picture(str(img_path), width=Inches(6.0))
                if section.get("image_caption"):
                    cap_para = doc.add_paragraph()
                    cap_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    cap_run = cap_para.add_run(section["image_caption"])
                    cap_run.font.size = Pt(9)
                    cap_run.font.color.rgb = RGBColor(0x71, 0x71, 0x7A)
                    cap_run.italic = True
        if section.get("columns"):
            add_column_table(doc, section["columns"])
        if section.get("rows"):
            add_rel_table(doc, section["rows"])
        doc.add_paragraph()

    # footer (§ 3.4 D127)
    add_footer(doc, meta, sample["summary"])

    doc.save(output_path)
    print(f"wrote {output_path} ({output_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    repo_root = Path(__file__).resolve().parents[3]
    output = repo_root / "docs" / "eval" / "samples" / "W9_ERD_sample.docx"
    output.parent.mkdir(parents=True, exist_ok=True)
    sample = build_sample()
    build_docx(sample, output)

    # 추가 — fallback 발생 케이스 sample 도 박음 (검수 UX axis 7 시각화)
    sample_fb = build_sample()
    sample_fb["fallback_used"] = True
    sample_fb["fallback_rate"] = 0.125  # 8 endpoint 중 1
    sample_fb["summary"] = {"high": 3, "med": 1, "low": 2}
    sample_fb["sections"][3]["desc_conf"] = "low"  # User description fallback
    sample_fb["sections"][4]["desc_conf"] = "low"  # Order description fallback
    output_fb = repo_root / "docs" / "eval" / "samples" / "W9_ERD_sample_fallback.docx"
    build_docx(sample_fb, output_fb)
