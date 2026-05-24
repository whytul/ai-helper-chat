"""테이블 정의서 산출물 sample .xlsx 생성.

§ 3.2 D119 vendor (openpyxl 첫 검증) + § 3.3 D135 fallback chain 3 (template 없이 코드로) +
§ 3.4 D127 .xlsx 메타 spec (표지 violet + 자동 amber sheet) +
§ 3.6 D149 표지 chip 박스 + axis 5 chip 위치 (.xlsx 첫 정착 — cell background + 작은 cell font).

CBD D9 (데이터베이스 설계서) 양식 답습 — page 77~81 작성 사례 기반:
  Sheet 1: 메타 (§ 3.4 axis 4 .xlsx spec)
  Sheet 2: 데이터베이스 목록 (CBD 영역 1 — DB ID / 명칭 / 주관부서 / 비고)
  Sheet 3: 데이터베이스 정의 (CBD 영역 2 — DB + Storage Group / Bufferpool / TS / 테이블 / 인덱스)
  Sheet 4: 테이블 명세 (CBD 영역 3 — 테이블 별 메타 + 컬럼 명세 통합, CBD 본질 답습)

실행: cd ai-service && uv run python ../docs/eval/samples/generate_w10_table_sample.py
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


# -------- § 3.6 chip 색 (.docx 일관) --------
CHIP_FILLS = {
    "high": PatternFill("solid", fgColor="DCFCE7"),  # green-100
    "med":  PatternFill("solid", fgColor="FEF3C7"),  # amber-100
    "low":  PatternFill("solid", fgColor="FEE2E2"),  # red-100
    "fallback": PatternFill("solid", fgColor="F4F4F5"),  # zinc-100
}
CHIP_FONTS = {
    "high": Font(name="Malgun Gothic", size=11, bold=True, color="15803D"),
    "med":  Font(name="Malgun Gothic", size=11, bold=True, color="B45309"),
    "low":  Font(name="Malgun Gothic", size=11, bold=True, color="B91C1C"),
    "fallback": Font(name="Malgun Gothic", size=11, bold=True, color="52525B"),
}
CHIP_LABEL = {"high": "HIGH", "med": "MED", "low": "LOW"}

# 표지 violet section (§ 3.4 D127 .xlsx)
VIOLET_FILL = PatternFill("solid", fgColor="EDE9FE")  # violet-100
VIOLET_HEADER_FILL = PatternFill("solid", fgColor="7C3AED")  # violet-600
VIOLET_HEADER_FONT = Font(name="Malgun Gothic", size=12, bold=True, color="FFFFFF")
AMBER_FILL = PatternFill("solid", fgColor="FEF3C7")  # amber-100
AMBER_HEADER_FILL = PatternFill("solid", fgColor="F59E0B")  # amber-500
AMBER_HEADER_FONT = Font(name="Malgun Gothic", size=12, bold=True, color="FFFFFF")
ZINC_HEADER_FILL = PatternFill("solid", fgColor="3F3F46")  # zinc-700
ZINC_HEADER_FONT = Font(name="Malgun Gothic", size=11, bold=True, color="FFFFFF")
ZINC_LABEL_FONT = Font(name="Malgun Gothic", size=10, color="71717A")  # zinc-500
SECTION_FILL = PatternFill("solid", fgColor="F4F4F5")  # zinc-100

THIN_BORDER = Border(
    left=Side(style="thin", color="D4D4D8"),
    right=Side(style="thin", color="D4D4D8"),
    top=Side(style="thin", color="D4D4D8"),
    bottom=Side(style="thin", color="D4D4D8"),
)


def build_sample() -> dict:
    return {
        "meta": {
            "title": "테이블 정의서 — User Domain",
            "project_name": "petclinic-demo",
            "subsystem": "user",
            "phase": "설계",
            "author": "박개발",
            "reviewer": "이검수",
            "version": "0.1.0",
            "git_sha": "a3f9c8d",
            "generated_at": datetime(2026, 5, 24, 14, 32),
        },
        "summary": {"high": 5, "med": 0, "low": 0},
        "fallback_used": False,
        "fallback_rate": 0.0,
        # CBD 영역 1 — 데이터베이스 목록 (DB level)
        "databases": [
            {
                "db_id": "PETCLINIC_DB",
                "db_name": "PetClinic",
                "owner_dept": "Demo (운영 환경 박은 후 정정)",
                "note": "사용자/주문 메인 DB",
            },
        ],
        # CBD 영역 2 — 데이터베이스 정의 (DB + 테이블 + 인덱스 join)
        # 1차 sample = 가짜 Storage Group / Bufferpool / TS / 인덱스 값 박음 (운영 환경 박은 후 정정)
        "db_definitions": [
            # (db_id, ts_id, ts_size, table_id, table_name, idx_id, idx_size)
            ("PETCLINIC_DB", "PC_TS_USER", "30MB", "TB_USER", "User", "IDX_USER", "10MB"),
            ("PETCLINIC_DB", "PC_TS_ORDER", "300MB", "TB_ORDER", "Order", "IDX_ORDER", "80MB"),
            ("PETCLINIC_DB", "PC_TS_CART", "50MB", "TB_CART", "Cart", "IDX_CART", "15MB"),
            ("PETCLINIC_DB", "PC_TS_OI", "600MB", "TB_ORDER_ITEM", "OrderItem", "IDX_OI", "120MB"),
            ("PETCLINIC_DB", "PC_TS_PAY", "350MB", "TB_PAYMENT", "Payment", "IDX_PAY", "70MB"),
        ],
        "db_global": {
            # 1차 sample 가짜 값 (운영 환경 박은 후 정정)
            "storage_group": "PC_SG_01",
            "bufferpool": "BP1",
            "index_bp": "BP2",
        },
        "tables": [
            {
                "id": "TB_USER",
                "name": "User",
                "description": "사용자 정보를 저장하는 메인 테이블",
                "conf": "high",
                "columns": [
                    # (컬럼명, 컬럼ID, 타입 및 길이, NotNull, PK, FK, IDX, 기본값, 제약조건)
                    ("id", "USER_ID", "BIGINT", "Y", "Y", "", "", "", "AUTO_INCREMENT"),
                    ("email", "USER_EMAIL", "VARCHAR(255)", "Y", "", "", "UQ_USER_EMAIL", "", "UNIQUE"),
                    ("name", "USER_NAME", "VARCHAR(100)", "Y", "", "", "", "", ""),
                    ("created_at", "USER_CREATED_AT", "DATETIME", "Y", "", "", "", "CURRENT_TIMESTAMP", ""),
                ],
                "metadata": {
                    "trigger": "없음",
                    "init_rows": "100",
                    "growth": "10/일",
                    "retention": "영구",
                    "max_rows": "100,000",
                    "size": "30MB",
                },
            },
            {
                "id": "TB_ORDER",
                "name": "Order",
                "description": "주문 정보를 저장하는 테이블 (User 와 N:1)",
                "conf": "high",
                "columns": [
                    ("id", "ORDER_ID", "BIGINT", "Y", "Y", "", "", "", "AUTO_INCREMENT"),
                    ("user_id", "ORDER_USER_ID", "BIGINT", "Y", "", "FK_ORDER_USER", "IDX_ORDER_USER", "", "REF User.id"),
                    ("total_amount", "ORDER_TOTAL", "DECIMAL(18,2)", "Y", "", "", "", "0.00", "총 주문 금액"),
                    ("status", "ORDER_STATUS", "VARCHAR(20)", "Y", "", "", "", "'PENDING'", "PENDING/PAID/CANCELLED"),
                    ("ordered_at", "ORDER_AT", "DATETIME", "Y", "", "", "IDX_ORDER_AT", "CURRENT_TIMESTAMP", ""),
                ],
                "metadata": {
                    "trigger": "없음",
                    "init_rows": "0",
                    "growth": "50/일",
                    "retention": "5년",
                    "max_rows": "1,000,000",
                    "size": "300MB",
                },
            },
            {
                "id": "TB_CART",
                "name": "Cart",
                "description": "사용자별 장바구니",
                "conf": "high",
                "columns": [
                    ("id", "CART_ID", "BIGINT", "Y", "Y", "", "", "", "AUTO_INCREMENT"),
                    ("user_id", "CART_USER_ID", "BIGINT", "Y", "", "FK_CART_USER", "IDX_CART_USER", "", "REF User.id"),
                    ("created_at", "CART_CREATED_AT", "DATETIME", "Y", "", "", "", "CURRENT_TIMESTAMP", ""),
                ],
                "metadata": {
                    "trigger": "없음",
                    "init_rows": "0",
                    "growth": "20/일",
                    "retention": "1년",
                    "max_rows": "500,000",
                    "size": "50MB",
                },
            },
            {
                "id": "TB_ORDER_ITEM",
                "name": "OrderItem",
                "description": "주문 내 항목 (Order 와 1:N)",
                "conf": "high",
                "columns": [
                    ("id", "ORDER_ITEM_ID", "BIGINT", "Y", "Y", "", "", "", "AUTO_INCREMENT"),
                    ("order_id", "OI_ORDER_ID", "BIGINT", "Y", "", "FK_OI_ORDER", "IDX_OI_ORDER", "", "REF Order.id"),
                    ("product_id", "OI_PRODUCT_ID", "BIGINT", "Y", "", "", "IDX_OI_PRODUCT", "", "REF Product.id"),
                    ("quantity", "OI_QUANTITY", "INTEGER", "Y", "", "", "", "1", "수량"),
                    ("price", "OI_PRICE", "DECIMAL(18,2)", "Y", "", "", "", "0.00", "단가"),
                ],
                "metadata": {
                    "trigger": "없음",
                    "init_rows": "0",
                    "growth": "150/일",
                    "retention": "5년",
                    "max_rows": "3,000,000",
                    "size": "600MB",
                },
            },
            {
                "id": "TB_PAYMENT",
                "name": "Payment",
                "description": "결제 정보 (Order 와 1:1)",
                "conf": "high",
                "columns": [
                    ("id", "PAYMENT_ID", "BIGINT", "Y", "Y", "", "", "", "AUTO_INCREMENT"),
                    ("order_id", "PAY_ORDER_ID", "BIGINT", "Y", "", "FK_PAY_ORDER", "UQ_PAY_ORDER", "", "UNIQUE, REF Order.id"),
                    ("method", "PAY_METHOD", "VARCHAR(20)", "Y", "", "", "", "", "CARD/BANK/POINT"),
                    ("amount", "PAY_AMOUNT", "DECIMAL(18,2)", "Y", "", "", "", "0.00", "결제 금액"),
                    ("status", "PAY_STATUS", "VARCHAR(20)", "Y", "", "", "", "'READY'", "READY/COMPLETED/FAILED"),
                    ("paid_at", "PAY_AT", "DATETIME", "N", "", "", "IDX_PAY_AT", "", "결제 완료 시각"),
                ],
                "metadata": {
                    "trigger": "AFTER UPDATE → 잔액 갱신",
                    "init_rows": "0",
                    "growth": "50/일",
                    "retention": "5년",
                    "max_rows": "1,000,000",
                    "size": "350MB",
                },
            },
        ],
    }


# -------- Sheet 1: 메타 (§ 3.4 axis 4 .xlsx spec) --------
def build_metadata_sheet(wb: Workbook, sample: dict) -> None:
    ws = wb.create_sheet("메타", 0)
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 50
    ws.column_dimensions["C"].width = 22
    ws.column_dimensions["D"].width = 50

    meta = sample["meta"]
    summary = sample["summary"]
    fallback_rate = sample["fallback_rate"]

    # 제목
    ws["A1"] = meta["title"]
    ws["A1"].font = Font(name="Malgun Gothic", size=20, bold=True, color="18181B")
    ws.merge_cells("A1:D1")
    ws.row_dimensions[1].height = 32

    # § 3.4 D127 표지 violet section (사용자 입력 메타)
    ws["A3"] = "표지 메타 (사용자 입력)"
    ws["A3"].fill = VIOLET_HEADER_FILL
    ws["A3"].font = VIOLET_HEADER_FONT
    ws["A3"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.merge_cells("A3:D3")
    ws.row_dimensions[3].height = 22

    violet_rows = [
        ("프로젝트", meta["project_name"], "서브시스템", meta["subsystem"]),
        ("단계", meta["phase"], "버전", f"v{meta['version']}"),
        ("작성자", meta["author"], "검수자", meta["reviewer"]),
    ]
    for idx, (label1, val1, label2, val2) in enumerate(violet_rows, start=4):
        ws.cell(row=idx, column=1, value=label1).font = ZINC_LABEL_FONT
        ws.cell(row=idx, column=2, value=val1).font = Font(name="Malgun Gothic", size=11, bold=True)
        ws.cell(row=idx, column=3, value=label2).font = ZINC_LABEL_FONT
        ws.cell(row=idx, column=4, value=val2).font = Font(name="Malgun Gothic", size=11, bold=True)
        for col in range(1, 5):
            cell = ws.cell(row=idx, column=col)
            cell.fill = VIOLET_FILL
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center", indent=1)

    # § 3.4 D127 amber section (자동 메타)
    ws["A8"] = "자동 메타"
    ws["A8"].fill = AMBER_HEADER_FILL
    ws["A8"].font = AMBER_HEADER_FONT
    ws["A8"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.merge_cells("A8:D8")
    ws.row_dimensions[8].height = 22

    amber_rows = [
        ("생성 시각", meta["generated_at"].strftime("%Y-%m-%d %H:%M"), "git sha", meta["git_sha"]),
        ("HIGH", str(summary["high"]), "MED", str(summary["med"])),
        ("LOW", str(summary["low"]), "fallback rate", f"{int(fallback_rate * 100)}%"),
    ]
    for idx, (label1, val1, label2, val2) in enumerate(amber_rows, start=9):
        ws.cell(row=idx, column=1, value=label1).font = ZINC_LABEL_FONT
        ws.cell(row=idx, column=2, value=val1).font = Font(name="Malgun Gothic", size=11, bold=True)
        ws.cell(row=idx, column=3, value=label2).font = ZINC_LABEL_FONT
        ws.cell(row=idx, column=4, value=val2).font = Font(name="Malgun Gothic", size=11, bold=True)
        for col in range(1, 5):
            cell = ws.cell(row=idx, column=col)
            cell.fill = AMBER_FILL
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center", indent=1)

    # § 3.6 D149 표지 chip 박스 (.xlsx 첫 정착 spec)
    ws["A13"] = "검수 신호"
    ws["A13"].font = Font(name="Malgun Gothic", size=10, bold=True, color="71717A")
    ws["A13"].alignment = Alignment(vertical="center")
    ws.row_dimensions[13].height = 18

    chip_row = 14
    ws.row_dimensions[chip_row].height = 32
    chip_cells = [
        ("high", summary["high"]),
        ("med", summary["med"]),
        ("low", summary["low"]),
    ]
    for col_idx, (conf, count) in enumerate(chip_cells, start=1):
        cell = ws.cell(row=chip_row, column=col_idx, value=f"{CHIP_LABEL[conf]}  {count}")
        cell.fill = CHIP_FILLS[conf]
        cell.font = CHIP_FONTS[conf]
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER
    # fallback chip
    cell = ws.cell(row=chip_row, column=4, value=f"fallback  {int(fallback_rate * 100)}%")
    cell.fill = CHIP_FILLS["fallback"]
    cell.font = CHIP_FONTS["fallback"]
    cell.alignment = Alignment(horizontal="center", vertical="center")
    cell.border = THIN_BORDER


# -------- helper: header row --------
def _write_header_row(ws, headers: list[str], widths: list[int], row: int = 1) -> None:
    for col_idx, (h, w) in enumerate(zip(headers, widths), start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = w
        cell = ws.cell(row=row, column=col_idx, value=h)
        cell.fill = ZINC_HEADER_FILL
        cell.font = ZINC_HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER
    ws.row_dimensions[row].height = 24


def _write_data_row(ws, values: list, row: int) -> None:
    for col_idx, val in enumerate(values, start=1):
        cell = ws.cell(row=row, column=col_idx, value=val)
        cell.border = THIN_BORDER
        cell.alignment = Alignment(vertical="center", indent=1)
        cell.font = Font(name="Malgun Gothic", size=10)


# -------- Sheet 2: 데이터베이스 목록 (CBD 영역 1) --------
def build_db_list_sheet(wb: Workbook, sample: dict) -> None:
    ws = wb.create_sheet("데이터베이스 목록")
    headers = ["데이터베이스 ID", "명칭", "주관부서", "비고"]
    widths = [22, 22, 32, 40]
    _write_header_row(ws, headers, widths)
    ws.freeze_panes = "A2"

    for row_idx, db in enumerate(sample["databases"], start=2):
        _write_data_row(ws, [db["db_id"], db["db_name"], db["owner_dept"], db["note"]], row_idx)


# -------- Sheet 3: 데이터베이스 정의 (CBD 영역 2) --------
def build_db_definition_sheet(wb: Workbook, sample: dict) -> None:
    ws = wb.create_sheet("데이터베이스 정의")
    headers = [
        "DB ID", "DB 명", "Storage Group", "Bufferpool", "인덱스 BP",
        "TS ID", "TS 용량", "테이블 ID", "테이블명", "인덱스 ID", "인덱스 용량", "비고",
    ]
    widths = [14, 14, 16, 12, 12, 14, 10, 16, 14, 14, 12, 18]
    _write_header_row(ws, headers, widths)
    ws.freeze_panes = "A2"

    db_lookup = {db["db_id"]: db["db_name"] for db in sample["databases"]}
    global_ = sample["db_global"]

    for row_idx, defn in enumerate(sample["db_definitions"], start=2):
        db_id, ts_id, ts_size, table_id, table_name, idx_id, idx_size = defn
        _write_data_row(ws, [
            db_id,
            db_lookup.get(db_id, db_id),
            global_["storage_group"],
            global_["bufferpool"],
            global_["index_bp"],
            ts_id,
            ts_size,
            table_id,
            table_name,
            idx_id,
            idx_size,
            "",
        ], row_idx)


# -------- Sheet 4: 테이블 명세 (CBD 영역 3 — 헤더 + 컬럼 표 통합) --------
def build_table_spec_sheet(wb: Workbook, sample: dict) -> None:
    """CBD D9 page 78 양식 답습 — 테이블 별 section = 헤더 표 + 컬럼 표 통합.

    한 entity = 1 section:
      [section heading + chip]
      [header 표 1: 테이블ID/테이블명/DB명/TS명/트리거 구성/테이블 설명]
      [data row 1]
      [header 표 2: 초기건수/증가량(일)/보관주기/최대건수/용량/비고]
      [data row 2]
      [(empty row)]
      [컬럼 명세 표 헤더: 컬럼명/컬럼ID/타입 및 길이/Not Null/PK/FK/IDX/기본값/제약조건]
      [컬럼 명세 표 data × N]
      [(empty row separator)]
    """
    ws = wb.create_sheet("테이블 명세")
    # 9 cols 통일 (컬럼 명세 spec 기준)
    widths = [18, 22, 18, 8, 6, 16, 18, 18, 30]
    for col_idx, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = w
    n_cols = len(widths)

    db_name = sample["databases"][0]["db_name"]
    ts_lookup = {defn[3]: defn[1] for defn in sample["db_definitions"]}

    section_header_fill = PatternFill("solid", fgColor="E4E4E7")  # zinc-200
    section_header_font = Font(name="Malgun Gothic", size=9, bold=True, color="3F3F46")

    current_row = 1
    for table in sample["tables"]:
        md = table["metadata"]

        # entity heading + chip
        section_cell = ws.cell(row=current_row, column=1,
                                value=f"  {table['name']}  ({table['id']})")
        section_cell.fill = SECTION_FILL
        section_cell.font = Font(name="Malgun Gothic", size=12, bold=True, color="18181B")
        section_cell.alignment = Alignment(vertical="center", indent=1)
        ws.merge_cells(start_row=current_row, start_column=1,
                       end_row=current_row, end_column=n_cols - 1)
        chip_cell = ws.cell(row=current_row, column=n_cols,
                            value=CHIP_LABEL[table["conf"]])
        chip_cell.fill = CHIP_FILLS[table["conf"]]
        chip_cell.font = CHIP_FONTS[table["conf"]]
        chip_cell.alignment = Alignment(horizontal="center", vertical="center")
        chip_cell.border = THIN_BORDER
        ws.row_dimensions[current_row].height = 22
        current_row += 1

        # header 표 1 — 테이블ID/테이블명/DB명/TS명/트리거/설명 (6 cols 박음, 7~9 비움)
        h1_keys = ["테이블ID", "테이블명", "데이터베이스명", "TS명", "트리거 구성", "테이블 설명"]
        for col_idx, val in enumerate(h1_keys, start=1):
            cell = ws.cell(row=current_row, column=col_idx, value=val)
            cell.fill = section_header_fill
            cell.font = section_header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER
        current_row += 1
        v1 = [table["id"], table["name"], db_name,
              ts_lookup.get(table["id"], ""), md["trigger"], table["description"]]
        for col_idx, val in enumerate(v1, start=1):
            cell = ws.cell(row=current_row, column=col_idx, value=val)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center", indent=1, wrap_text=True)
            cell.font = Font(name="Malgun Gothic", size=10)
        current_row += 1

        # header 표 2 — 초기건수/증가량/보관주기/최대건수/용량/비고 (6 cols)
        h2_keys = ["초기건수", "증가량(일)", "보관주기", "최대건수", "용량", "비고"]
        for col_idx, val in enumerate(h2_keys, start=1):
            cell = ws.cell(row=current_row, column=col_idx, value=val)
            cell.fill = section_header_fill
            cell.font = section_header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER
        current_row += 1
        v2 = [md["init_rows"], md["growth"], md["retention"],
              md["max_rows"], md["size"], ""]
        for col_idx, val in enumerate(v2, start=1):
            cell = ws.cell(row=current_row, column=col_idx, value=val)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center", indent=1)
            cell.font = Font(name="Malgun Gothic", size=10)
        current_row += 1

        # 빈 row (간격)
        current_row += 1

        # 컬럼 명세 표 헤더 (9 cols 풀세트)
        col_headers = ["컬럼명", "컬럼ID", "타입 및 길이", "Not Null",
                       "PK", "FK", "IDX", "기본값", "제약조건"]
        for col_idx, val in enumerate(col_headers, start=1):
            cell = ws.cell(row=current_row, column=col_idx, value=val)
            cell.fill = ZINC_HEADER_FILL
            cell.font = ZINC_HEADER_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER
        ws.row_dimensions[current_row].height = 22
        current_row += 1

        # 컬럼 data rows
        for col_data in table["columns"]:
            for col_idx, val in enumerate(col_data, start=1):
                cell = ws.cell(row=current_row, column=col_idx, value=val)
                cell.border = THIN_BORDER
                cell.alignment = Alignment(vertical="center", indent=1)
                cell.font = Font(name="Malgun Gothic", size=10)
                # PK/FK column 강조
                if col_idx in (5, 6) and val:
                    cell.fill = PatternFill("solid", fgColor="EDE9FE")
                    cell.font = Font(name="Malgun Gothic", size=10, bold=True, color="6D28D9")
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col_idx == 4:  # Not Null
                    cell.alignment = Alignment(horizontal="center", vertical="center")
            current_row += 1

        # entity 간 빈 행 separator (2 row)
        current_row += 2


def build_xlsx(sample: dict, output_path: Path) -> None:
    wb = Workbook()
    # default Sheet 제거
    wb.remove(wb.active)

    # core properties (§ 3.4 메타 일관)
    cp = wb.properties
    cp.title = sample["meta"]["title"]
    cp.creator = sample["meta"]["author"]
    cp.subject = sample["meta"]["project_name"]
    cp.description = (
        f"version={sample['meta']['version']} git={sample['meta']['git_sha']} "
        f"— 테이블 정의서 (CBD D9)"
    )
    cp.created = sample["meta"]["generated_at"]

    build_metadata_sheet(wb, sample)
    build_db_list_sheet(wb, sample)
    build_db_definition_sheet(wb, sample)
    build_table_spec_sheet(wb, sample)

    wb.save(output_path)
    print(f"wrote {output_path} ({output_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    samples_dir = Path(__file__).parent
    output = samples_dir / "W10_TABLE_sample.xlsx"
    sample = build_sample()
    build_xlsx(sample, output)

    # fallback 케이스
    sample_fb = build_sample()
    sample_fb["fallback_used"] = True
    sample_fb["fallback_rate"] = 0.125
    sample_fb["summary"] = {"high": 3, "med": 1, "low": 1}
    sample_fb["tables"][3]["conf"] = "med"
    sample_fb["tables"][4]["conf"] = "low"
    output_fb = samples_dir / "W10_TABLE_sample_fallback.xlsx"
    build_xlsx(sample_fb, output_fb)
