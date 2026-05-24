from ai_helper_ai.services.document_chunker import chunk_markdown, slugify


def test_slugify_basic():
    assert slugify("OAuth Flow") == "oauth-flow"
    assert slugify("  Multiple   spaces  ") == "multiple-spaces"
    assert slugify("한글 제목 박힘") == "한글-제목-박힘"
    assert slugify("!!! @@@") == "section"  # fallback


def test_h1_h2_h3_split():
    md = """# Guide

intro 본문.

## Authentication

auth body.

### OAuth Flow

oauth body.

### SAML

saml body.

## Authorization

authz body.
"""
    chunks = chunk_markdown(md, "user-guide.md")
    titles = [c.payload["section_title"] for c in chunks]
    assert titles == ["Guide", "Authentication", "OAuth Flow", "SAML", "Authorization"]

    # heading level
    levels = [c.payload["heading_level"] for c in chunks]
    assert levels == [1, 2, 3, 3, 2]


def test_section_path_hierarchy():
    md = """# Guide

g body.

## Auth

a body.

### OAuth

o body.
"""
    chunks = chunk_markdown(md, "doc.md")
    paths = [c.payload["section_path"] for c in chunks]
    assert paths == ["Guide", "Guide > Auth", "Guide > Auth > OAuth"]


def test_natural_key_format():
    md = "# OAuth Flow\n\nbody.\n"
    chunks = chunk_markdown(md, "user-guide/auth.md")
    assert len(chunks) == 1
    assert chunks[0].id == "doc:user-guide/auth.md:section:oauth-flow"


def test_empty_section_skipped():
    md = """# A

a body.

## B

### C

c body.
"""
    # B 는 body 없음 — skip. A + C 만 박힘.
    chunks = chunk_markdown(md, "doc.md")
    titles = [c.payload["section_title"] for c in chunks]
    assert titles == ["A", "C"]


def test_h4_treated_as_body():
    md = """# A

intro.

#### h4 박힌 줄

이건 H4 — A 본문 안 박힘.
"""
    chunks = chunk_markdown(md, "doc.md")
    assert len(chunks) == 1
    assert chunks[0].payload["section_title"] == "A"
    assert "h4 박힌 줄" in chunks[0].text


def test_preamble_ignored():
    md = """preamble 박힌 줄 (heading 박히기 전).

# First

body.
"""
    chunks = chunk_markdown(md, "doc.md")
    assert len(chunks) == 1
    assert chunks[0].payload["section_title"] == "First"
    assert "preamble" not in chunks[0].text


def test_payload_keys():
    md = "# Title\n\nbody.\n"
    chunks = chunk_markdown(md, "x.md")
    expected_keys = {"doc_path", "section_title", "heading_level", "anchor", "section_path"}
    assert set(chunks[0].payload.keys()) == expected_keys
