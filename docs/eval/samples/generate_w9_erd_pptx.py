"""W9 ERD source .pptx 생성 — .docx 산출물의 부속 자료 (mermaid source 보관 + 발표용).

§ 3.2 D119 vendor (python-pptx) — § 3.5 D138 의 .ppt format 적용 spec stub.
.docx 산출물 안 PNG 박힘 한계 (raster 편집 X) 우회 — .pptx 안 mermaid source 박아
검수자가 source 추출 → mermaid.live / mermaid-cli 재렌더 → .docx PNG 교체.

3 slide 구조:
  1. Title — 제목 + 메타 + 검수 chip 박스 (§ 3.6 D149 일관)
  2. 전체 ERD — mermaid PNG embed (slide 풀 영역) + 캡션
  3. Mermaid source — 코드 텍스트 박스 (JetBrains Mono 폰트, 복사 가능) + 재렌더 가이드

실행: cd ai-service && uv run python ../docs/eval/samples/generate_w9_erd_pptx.py
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Cm, Emu, Inches, Pt


# -------- § 3.6 chip 색 (.docx 일관) --------
CHIP_COLORS = {
    "high": RGBColor(0x15, 0x80, 0x3D),
    "med":  RGBColor(0xB4, 0x53, 0x09),
    "low":  RGBColor(0xB9, 0x1C, 0x1C),
}
CHIP_BG = {
    "high": RGBColor(0xDC, 0xFC, 0xE7),
    "med":  RGBColor(0xFE, 0xF3, 0xC7),
    "low":  RGBColor(0xFE, 0xE2, 0xE2),
}
CHIP_LABEL = {"high": "HIGH", "med": "MED", "low": "LOW"}

VIOLET_600 = RGBColor(0x7C, 0x3A, 0xED)
VIOLET_700 = RGBColor(0x6D, 0x28, 0xD9)
ZINC_500 = RGBColor(0x71, 0x71, 0x7A)
ZINC_700 = RGBColor(0x3F, 0x3F, 0x46)
ZINC_900 = RGBColor(0x18, 0x18, 0x1B)
AMBER_700 = RGBColor(0xB4, 0x53, 0x09)
AMBER_BG = RGBColor(0xFE, 0xF3, 0xC7)


def add_chip_shape(slide, left, top, width, height, conf: str, count: int) -> None:
    """§ 3.6 D149 .pptx 의 표지 chip 박스 한 cell."""
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = CHIP_BG[conf]
    shape.line.color.rgb = CHIP_COLORS[conf]
    shape.line.width = Pt(1)
    tf = shape.text_frame
    tf.margin_left = Cm(0.1)
    tf.margin_right = Cm(0.1)
    tf.margin_top = Cm(0.1)
    tf.margin_bottom = Cm(0.1)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = f"{CHIP_LABEL[conf]}  {count}"
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = CHIP_COLORS[conf]


def add_fallback_chip(slide, left, top, width, height, fallback_rate: float) -> None:
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor(0xF4, 0xF4, 0xF5)
    shape.line.color.rgb = ZINC_500
    shape.line.width = Pt(1)
    tf = shape.text_frame
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = f"fallback  {int(fallback_rate * 100)}%"
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = ZINC_700


def build_title_slide(prs, meta: dict, summary: dict, fallback_rate: float) -> None:
    """Slide 1 — Title + 메타 + 검수 chip 박스."""
    blank_layout = prs.slide_layouts[6]  # blank
    slide = prs.slides.add_slide(blank_layout)

    # 제목
    title_box = slide.shapes.add_textbox(Cm(2), Cm(2.5), Cm(28), Cm(2.5))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    run = p.add_run()
    run.text = meta["title"]
    run.font.size = Pt(36)
    run.font.bold = True
    run.font.color.rgb = ZINC_900

    # 부제 (source 자료 안내)
    subtitle_box = slide.shapes.add_textbox(Cm(2), Cm(5.2), Cm(28), Cm(1))
    p = subtitle_box.text_frame.paragraphs[0]
    run = p.add_run()
    run.text = "ERD source 자료 (.docx 산출물의 mermaid 다이어그램 원본)"
    run.font.size = Pt(14)
    run.font.italic = True
    run.font.color.rgb = ZINC_500

    # 메타 박스
    meta_box = slide.shapes.add_textbox(Cm(2), Cm(7.5), Cm(28), Cm(6))
    tf = meta_box.text_frame
    tf.word_wrap = True
    rows = [
        ("프로젝트", meta["project_name"]),
        ("서브시스템", meta["subsystem"]),
        ("단계", meta["phase"]),
        ("작성자", meta["author"]),
        ("검수자", meta["reviewer"]),
        ("버전", f"v{meta['version']} · git {meta['git_sha']}"),
        ("생성", meta["generated_at"].strftime("%Y-%m-%d %H:%M")),
    ]
    for idx, (label, val) in enumerate(rows):
        if idx == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        run_l = p.add_run()
        run_l.text = f"{label}   "
        run_l.font.size = Pt(14)
        run_l.font.color.rgb = ZINC_500
        run_l.font.bold = True
        run_v = p.add_run()
        run_v.text = val
        run_v.font.size = Pt(14)
        run_v.font.color.rgb = ZINC_900

    # 검수 chip 박스 (§ 3.6 D149)
    label_box = slide.shapes.add_textbox(Cm(2), Cm(15.5), Cm(28), Cm(0.7))
    p = label_box.text_frame.paragraphs[0]
    run = p.add_run()
    run.text = "검수 신호"
    run.font.size = Pt(11)
    run.font.bold = True
    run.font.color.rgb = ZINC_500

    chip_top = Cm(16.3)
    chip_w = Cm(4.5)
    chip_h = Cm(1.4)
    add_chip_shape(slide, Cm(2), chip_top, chip_w, chip_h, "high", summary["high"])
    add_chip_shape(slide, Cm(7), chip_top, chip_w, chip_h, "med", summary["med"])
    add_chip_shape(slide, Cm(12), chip_top, chip_w, chip_h, "low", summary["low"])
    add_fallback_chip(slide, Cm(17), chip_top, Cm(5), chip_h, fallback_rate)


def build_erd_slide(prs, png_path: Path, caption: str) -> None:
    """Slide 2 — 전체 ERD PNG + 캡션."""
    blank_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank_layout)

    # 헤더
    title_box = slide.shapes.add_textbox(Cm(2), Cm(0.8), Cm(28), Cm(1.2))
    p = title_box.text_frame.paragraphs[0]
    run = p.add_run()
    run.text = "전체 ERD"
    run.font.size = Pt(24)
    run.font.bold = True
    run.font.color.rgb = ZINC_900

    # PNG embed — slide 풀 영역 (가운데 정렬)
    # widescreen slide 33.87 x 19.05 cm. left=2cm, top=2.5cm, width=30cm 정도.
    slide.shapes.add_picture(
        str(png_path),
        Cm(2),
        Cm(2.5),
        width=Cm(29.87),
    )

    # 캡션
    cap_box = slide.shapes.add_textbox(Cm(2), Cm(17.5), Cm(28), Cm(1))
    p = cap_box.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = caption
    run.font.size = Pt(11)
    run.font.italic = True
    run.font.color.rgb = ZINC_500


def build_source_slide(prs, mmd_path: Path) -> None:
    """Slide 3 — Mermaid source + 재렌더 가이드."""
    blank_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank_layout)

    # 헤더
    title_box = slide.shapes.add_textbox(Cm(2), Cm(0.8), Cm(28), Cm(1.2))
    p = title_box.text_frame.paragraphs[0]
    run = p.add_run()
    run.text = "Mermaid source"
    run.font.size = Pt(24)
    run.font.bold = True
    run.font.color.rgb = ZINC_900

    # 부제
    sub_box = slide.shapes.add_textbox(Cm(2), Cm(2.2), Cm(28), Cm(0.8))
    p = sub_box.text_frame.paragraphs[0]
    run = p.add_run()
    run.text = (
        "검수자가 ERD 의심 시 ai-helper UI 의 ERD 편집기에서 source 수정 → "
        "실시간 mermaid.js 미리보기 → Export 재호출. 외부 서비스 의존 0."
    )
    run.font.size = Pt(11)
    run.font.italic = True
    run.font.color.rgb = ZINC_500

    # source 코드 박스 (JetBrains Mono — 미보장 환경 fallback = Consolas/Menlo)
    code = mmd_path.read_text(encoding="utf-8")
    code_box = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Cm(2), Cm(3.5), Cm(30), Cm(11.5)
    )
    code_box.fill.solid()
    code_box.fill.fore_color.rgb = RGBColor(0x18, 0x18, 0x1B)  # zinc-900 (dark)
    code_box.line.fill.background()
    tf = code_box.text_frame
    tf.word_wrap = True
    tf.margin_left = Cm(0.5)
    tf.margin_right = Cm(0.5)
    tf.margin_top = Cm(0.4)
    tf.margin_bottom = Cm(0.4)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    run = p.add_run()
    run.text = code
    run.font.name = "JetBrains Mono"
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor(0xF4, 0xF4, 0xF5)  # zinc-100

    # 재렌더 가이드 (amber callout)
    guide_box = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Cm(2), Cm(15.4), Cm(30), Cm(3)
    )
    guide_box.fill.solid()
    guide_box.fill.fore_color.rgb = AMBER_BG
    guide_box.line.color.rgb = AMBER_700
    guide_box.line.width = Pt(0.5)
    tf = guide_box.text_frame
    tf.margin_left = Cm(0.5)
    tf.margin_right = Cm(0.5)
    tf.margin_top = Cm(0.3)
    tf.margin_bottom = Cm(0.3)
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = "💡 재렌더 흐름 (production)"
    run.font.size = Pt(11)
    run.font.bold = True
    run.font.color.rgb = AMBER_700
    p2 = tf.add_paragraph()
    run2 = p2.add_run()
    run2.text = (
        "ai-helper UI ERD 편집기 → source 수정 → 실시간 mermaid.js 미리보기 → "
        "Export 재호출 (UI 측 mermaid.js → Canvas → PNG → base64 → ai-service → "
        "python-docx add_picture, § 3.2 D120) → 새 버전 .docx archive (§ 3.7 D86)"
    )
    run2.font.size = Pt(10)
    run2.font.color.rgb = AMBER_700
    p3 = tf.add_paragraph()
    run3 = p3.add_run()
    run3.text = (
        "※ 본 sample 의 PNG = mermaid-cli + system Chrome 1회성 렌더 (검증용). "
        "production 렌더 위치 = 검수자 브라우저 (ai-helper-ui 의 Mermaid.tsx 자산)."
    )
    run3.font.size = Pt(9)
    run3.font.italic = True
    run3.font.color.rgb = AMBER_700


def build_pptx(sample: dict, png_path: Path, mmd_path: Path, output_path: Path) -> None:
    prs = Presentation()
    # widescreen 16:9 (default)
    prs.slide_width = Cm(33.87)
    prs.slide_height = Cm(19.05)

    # core properties (§ 3.4 메타 일관)
    cp = prs.core_properties
    cp.title = sample["meta"]["title"]
    cp.author = sample["meta"]["author"]
    cp.subject = sample["meta"]["project_name"]
    cp.comments = (
        f"version={sample['meta']['version']} git={sample['meta']['git_sha']} "
        f"— ERD source 자료 (.docx 부속)"
    )
    cp.created = sample["meta"]["generated_at"]

    build_title_slide(prs, sample["meta"], sample["summary"], sample["fallback_rate"])
    build_erd_slide(
        prs,
        png_path,
        "ERD ID: PETCLINIC_ERD_001 · ERD 명: User Domain",
    )
    build_source_slide(prs, mmd_path)

    prs.save(output_path)
    print(f"wrote {output_path} ({output_path.stat().st_size:,} bytes)")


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
        "fallback_rate": 0.0,
    }


if __name__ == "__main__":
    samples_dir = Path(__file__).parent
    png_path = samples_dir / "w9_erd.png"
    mmd_path = samples_dir / "w9_erd.mmd"
    if not png_path.exists() or not mmd_path.exists():
        raise SystemExit(
            f"missing source: {png_path} or {mmd_path} — "
            "generate_w9_erd_sample.py 먼저 실행 + mermaid-cli 로 PNG 박음"
        )

    output = samples_dir / "W9_ERD_source.pptx"
    sample = build_sample()
    build_pptx(sample, png_path, mmd_path, output)

    # fallback 케이스도 박음 — 동일 source, summary 만 차이
    sample_fb = build_sample()
    sample_fb["summary"] = {"high": 3, "med": 1, "low": 2}
    sample_fb["fallback_rate"] = 0.125
    output_fb = samples_dir / "W9_ERD_source_fallback.pptx"
    build_pptx(sample_fb, png_path, mmd_path, output_fb)
