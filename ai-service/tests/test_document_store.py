"""G1 document_store 단위 테스트 — 파일시스템 스캔/읽기/path traversal/title 추출.

count_tokens_batch(bge-m3 로드)는 글자 수로 모킹해 모델 미사용 빠른 경로.
"""

from __future__ import annotations

import pytest

from ai_helper_ai.services import document_store


@pytest.fixture
def docs_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(document_store.settings, "fulltext_docs_dir", str(tmp_path))
    monkeypatch.setattr(document_store, "count_tokens_batch", lambda texts: [len(t) for t in texts])
    return tmp_path


def test_list_documents_empty_when_dir_missing(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(document_store.settings, "fulltext_docs_dir", str(tmp_path / "nope"))
    assert document_store.list_documents() == []


def test_list_documents_filters_and_sorts(docs_dir) -> None:
    (docs_dir / "a.md").write_text("# Title A\n본문", encoding="utf-8")
    (docs_dir / "b.txt").write_text("plain", encoding="utf-8")
    (docs_dir / "ignore.pdf").write_text("x", encoding="utf-8")  # 비텍스트 → 제외

    docs = document_store.list_documents()

    assert [d.doc_id for d in docs] == ["a.md", "b.txt"]
    a = docs[0]
    assert a.title == "Title A"
    assert a.format == "md"
    assert a.char_count == len("# Title A\n본문")
    assert a.token_count == len("# Title A\n본문")  # 모킹된 tokenizer = 글자 수


def test_list_documents_includes_nested(docs_dir) -> None:
    (docs_dir / "sub").mkdir()
    (docs_dir / "sub" / "c.md").write_text("# C", encoding="utf-8")
    assert [d.doc_id for d in document_store.list_documents()] == ["sub/c.md"]


def test_read_document(docs_dir) -> None:
    (docs_dir / "a.md").write_text("hello", encoding="utf-8")
    assert document_store.read_document("a.md") == "hello"


def test_read_document_missing_raises(docs_dir) -> None:
    with pytest.raises(document_store.DocumentNotFoundError):
        document_store.read_document("nope.md")


def test_read_document_path_traversal_blocked(docs_dir, tmp_path) -> None:
    # 저장소 밖 파일은 실제로 존재해도 거부돼야 함.
    (tmp_path.parent / "secret.md").write_text("secret", encoding="utf-8")
    with pytest.raises(document_store.DocumentNotFoundError):
        document_store.read_document("../secret.md")


def test_extract_title_uses_first_h1() -> None:
    # H2 는 무시하고 첫 H1 을 제목으로.
    assert document_store.extract_title("## H2 only\n# H1 later", "fb") == "H1 later"


def test_extract_title_fallback_when_no_h1() -> None:
    assert document_store.extract_title("no heading here", "fallback") == "fallback"
