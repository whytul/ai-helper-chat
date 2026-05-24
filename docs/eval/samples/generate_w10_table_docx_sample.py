"""테이블 정의서 산출물 sample .docx 생성 — CBD D9 양식 답습.

§ 3.2 D119 vendor (python-docx) + § 3.3 D135 fallback chain 3 (template 없이 코드로) +
§ 3.4 D127 .docx 메타 spec (표지 page + footer + core_properties) +
§ 3.6 chip (표지 chip 박스 + heading margin chip + fallback callout).

CBD D9 양식 위→아래 답습 — page 81 작성 사례 기반:
  1. NIA head 2 표 (작성 이력 + 산출물 식별)
  2. 표지 chip 박스 (§ 3.6 D149)
  3. 본문:
     3.1 데이터베이스 목록 (CBD 영역 1)
     3.2 데이터베이스 정의 (CBD 영역 2)
     3.3 테이블 명세 (CBD 영역 3) — 5 entity 별 section + 컬럼 명세 (영역 4) 통합
  4. footer (§ 3.4 D127)

ERD sample (.docx) 의 helper 함수 자산 재사용.

실행: cd ai-service && uv run python ../docs/eval/samples/generate_w10_table_docx_sample.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# ERD sample 의 helper 자산 재사용
sys.path.insert(0, str(Path(__file__).parent))
from generate_w9_erd_sample import (  # noqa: E402
    CHIP_BG,
    CHIP_COLORS,
    CHIP_LABEL,
    add_chip_run,
    add_cover_chips,
    add_fallback_callout_if_needed,
    add_footer,
    add_heading_with_margin_chip,
    add_nia_head_tables,
    set_core_properties,
    shade_cell,
)
from generate_w10_table_sample import build_sample  # noqa: E402

from docx import Document  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402


# -------- CBD 영역 1 — 데이터베이스 목록 표 --------
def add_db_list_table(doc, databases: list[dict]) -> None:
    headers = ["데이터베이스 ID", "명칭", "주관부서", "비고"]
    tbl = doc.add_table(rows=len(databases) + 1, cols=len(headers))
    tbl.style = "Light Grid Accent 1"
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    for row_idx, db in enumerate(databases, start=1):
        cells = [db["db_id"], db["db_name"], db["owner_dept"], db["note"]]
        for i, val in enumerate(cells):
            cell = tbl.rows[row_idx].cells[i]
            cell.text = val
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(9)


# -------- CBD 영역 2 — 데이터베이스 정의 표 --------
def add_db_definition_table(doc, sample: dict) -> None:
    headers = [
        "DB ID", "DB명", "Storage Group", "Bufferpool", "인덱스 BP",
        "TS ID", "TS 용량", "테이블 ID", "테이블명", "인덱스 ID", "인덱스 용량", "비고",
    ]
    rows = sample["db_definitions"]
    db_lookup = {db["db_id"]: db["db_name"] for db in sample["databases"]}
    global_ = sample["db_global"]

    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.style = "Light Grid Accent 1"
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(8)
    for row_idx, defn in enumerate(rows, start=1):
        db_id, ts_id, ts_size, table_id, table_name, idx_id, idx_size = defn
        vals = [
            db_id, db_lookup.get(db_id, db_id),
            global_["storage_group"], global_["bufferpool"], global_["index_bp"],
            ts_id, ts_size, table_id, table_name, idx_id, idx_size, "",
        ]
        for i, v in enumerate(vals):
            cell = tbl.rows[row_idx].cells[i]
            cell.text = str(v)
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(8)


# -------- CBD 영역 3 — 테이블 명세 (entity 별 section) + 영역 4 컬럼 명세 통합 --------
def add_table_spec_section(doc, table: dict, sample: dict) -> None:
    md = table["metadata"]
    db_name = sample["databases"][0]["db_name"]
    ts_lookup = {defn[3]: defn[1] for defn in sample["db_definitions"]}

    # entity heading + margin chip
    add_heading_with_margin_chip(
        doc, f"{table['name']}  ({table['id']})", level=3, conf=table["conf"]
    )

    # header 표 1 — 테이블ID/테이블명/DB명/TS명/트리거 구성/테이블 설명
    h1_tbl = doc.add_table(rows=2, cols=6)
    h1_tbl.style = "Light Grid Accent 1"
    h1_headers = ["테이블ID", "테이블명", "데이터베이스명", "TS명", "트리거 구성", "테이블 설명"]
    for i, h in enumerate(h1_headers):
        cell = h1_tbl.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    h1_vals = [
        table["id"], table["name"], db_name,
        ts_lookup.get(table["id"], ""), md["trigger"], table["description"],
    ]
    for i, v in enumerate(h1_vals):
        cell = h1_tbl.rows[1].cells[i]
        cell.text = str(v)
        for run in cell.paragraphs[0].runs:
            run.font.size = Pt(9)

    doc.add_paragraph()

    # header 표 2 — 초기건수/증가량/보관주기/최대건수/용량/비고
    h2_tbl = doc.add_table(rows=2, cols=6)
    h2_tbl.style = "Light Grid Accent 1"
    h2_headers = ["초기건수", "증가량(일)", "보관주기", "최대건수", "용량", "비고"]
    for i, h in enumerate(h2_headers):
        cell = h2_tbl.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)
    h2_vals = [md["init_rows"], md["growth"], md["retention"],
               md["max_rows"], md["size"], ""]
    for i, v in enumerate(h2_vals):
        cell = h2_tbl.rows[1].cells[i]
        cell.text = str(v)
        for run in cell.paragraphs[0].runs:
            run.font.size = Pt(9)

    doc.add_paragraph()

    # CBD 영역 4 — 컬럼 명세 (9 cols)
    col_headers = ["컬럼명", "컬럼ID", "타입 및 길이", "Not Null", "PK", "FK", "IDX", "기본값", "제약조건"]
    col_tbl = doc.add_table(rows=len(table["columns"]) + 1, cols=len(col_headers))
    col_tbl.style = "Light Grid Accent 1"
    for i, h in enumerate(col_headers):
        cell = col_tbl.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(8)
    for row_idx, col_data in enumerate(table["columns"], start=1):
        for i, val in enumerate(col_data):
            cell = col_tbl.rows[row_idx].cells[i]
            cell.text = str(val)
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(8)
                # PK/FK 강조
                if i in (4, 5) and val:
                    run.bold = True
                    run.font.color.rgb = RGBColor(0x6D, 0x28, 0xD9)

    doc.add_paragraph()


def build_docx(sample: dict, output_path: Path) -> None:
    doc = Document()

    # 기본 스타일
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

    doc.add_page_break()

    # === 본문 ===
    # fallback callout (조건부, § 3.6 D150)
    add_fallback_callout_if_needed(doc, sample["fallback_used"])

    # 1. 데이터베이스 목록 (CBD 영역 1)
    add_heading_with_margin_chip(doc, "1. 데이터베이스 목록", level=2, conf="high")
    add_db_list_table(doc, sample["databases"])
    doc.add_paragraph()

    # 2. 데이터베이스 정의 (CBD 영역 2)
    add_heading_with_margin_chip(doc, "2. 데이터베이스 정의", level=2, conf="high")
    add_db_definition_table(doc, sample)
    doc.add_paragraph()

    # 3. 테이블 명세 (CBD 영역 3 + 영역 4 통합)
    add_heading_with_margin_chip(doc, "3. 테이블 명세", level=2, conf="high")
    doc.add_paragraph(
        "각 테이블 별 명세 + 컬럼 spec (CBD 영역 3+4 통합)"
    )
    doc.add_paragraph()
    for table in sample["tables"]:
        add_table_spec_section(doc, table, sample)

    # footer (§ 3.4 D127)
    add_footer(doc, meta, sample["summary"])

    doc.save(output_path)
    print(f"wrote {output_path} ({output_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    samples_dir = Path(__file__).parent
    output = samples_dir / "W10_TABLE_sample.docx"
    sample = build_sample()
    build_docx(sample, output)

    # fallback 케이스
    sample_fb = build_sample()
    sample_fb["fallback_used"] = True
    sample_fb["fallback_rate"] = 0.125
    sample_fb["summary"] = {"high": 3, "med": 1, "low": 1}
    sample_fb["tables"][3]["conf"] = "med"  # OrderItem
    sample_fb["tables"][4]["conf"] = "low"  # Payment
    output_fb = samples_dir / "W10_TABLE_sample_fallback.docx"
    build_docx(sample_fb, output_fb)
