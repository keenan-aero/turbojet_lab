"""Tests for tools/export_code_pdf.py, the submission PDF builder (SPEC 13.4)."""

import re
import subprocess

import pytest
from pypdf import PdfReader

from tools import export_code_pdf as exporter

REPO_ROOT = exporter.REPO_ROOT


@pytest.fixture(scope="module")
def built_pdf(tmp_path_factory):
    output = tmp_path_factory.mktemp("pdf") / "nested" / "source_code.pdf"
    documents = exporter.build_pdf(output)
    return output, documents, PdfReader(str(output))


def git_ignored(names):
    """Return the names git ignores (none if git is unavailable)."""
    try:
        done = subprocess.run(["git", "-C", str(REPO_ROOT), "check-ignore", "--stdin"], input="\n".join(names),
                              capture_output=True, text=True)
    except OSError:
        return set()
    return set(done.stdout.splitlines())


def test_collects_every_python_file_requirements_and_readme():
    collected = exporter.collect_source_files()
    expected_python = {
        path.relative_to(REPO_ROOT).as_posix()
        for path in REPO_ROOT.rglob("*.py")
        if not exporter.EXCLUDED_DIRECTORIES & set(path.relative_to(REPO_ROOT).parts)
    }
    expected_python -= git_ignored(expected_python)
    assert expected_python <= set(collected)
    for name in ("README.md", "requirements.txt", "requirements-dev.txt", "app.py", "ui/frontend/engine_diagram.js",
                 "ui/frontend/index.html"):
        assert name in collected
    assert len(collected) == len(set(collected))


def test_excludes_non_source_files():
    collected = exporter.collect_source_files()
    for name in collected:
        assert name.endswith(exporter.SOURCE_SUFFIXES) or name in exporter.NAMED_SOURCE_FILES
        assert not name.startswith((".venv/", "results/", "submission/"))
    assert "SPEC.md" not in collected
    assert "CLAUDE.md" not in collected


def test_local_and_third_party_folders_stay_out_with_or_without_git(monkeypatch):
    for name in ("deliverables/build_report.py", "ui/frontend/vendor/three/three.js", "submission/x.py"):
        assert not exporter.is_source_file(name)
    monkeypatch.setattr(exporter, "_git_listed_files", lambda root: None)
    assert not [name for name in exporter.collect_source_files() if name.startswith("deliverables/")]


def test_files_are_in_reading_order():
    collected = exporter.collect_source_files()
    assert collected[:4] == ["README.md", "requirements.txt", "requirements-dev.txt", "app.py"]
    thermo_files = [name for name in collected if name.startswith("thermo/")]
    assert thermo_files[0] == "thermo/__init__.py"
    test_positions = [index for index, name in enumerate(collected) if name.startswith("tests/")]
    thermo_positions = [index for index, name in enumerate(collected) if name.startswith("thermo/")]
    assert max(thermo_positions) < min(test_positions)


def test_walk_fallback_matches_git_listing(monkeypatch):
    with_git = exporter.collect_source_files()
    monkeypatch.setattr(exporter, "_git_listed_files", lambda root: None)
    without_git = exporter.collect_source_files()
    assert set(with_git) <= set(without_git)


def test_wrapping_keeps_every_character():
    text = "x" * (2 * exporter.CHARS_PER_ROW + 7)
    rows = exporter.wrap_text(text)
    assert [len(row) for row in rows] == [exporter.CHARS_PER_ROW, exporter.CHARS_PER_ROW, 7]
    assert "".join(rows) == text
    assert exporter.wrap_text("") == [""]


def test_unprintable_characters_are_marked_not_dropped():
    text, replaced = exporter.printable_text("eta " + chr(0x3B7) + " = 0.9\tok")  # chr keeps this file ASCII
    assert text == "eta <U+03B7> = 0.9 ok"
    assert replaced == 1
    assert exporter.printable_text("plain ascii") == ("plain ascii", 0)


def test_layout_numbers_every_line_and_marks_continuations(tmp_path):
    long_line = "y" * (exporter.CHARS_PER_ROW + 3)
    (tmp_path / "sample.py").write_text(f"first\n{long_line}\n\nlast\n", encoding="utf-8")
    document = exporter.layout_file(tmp_path, "sample.py")
    rows = [row for page in document.pages for row in page]
    assert [row.number for row in rows] == [1, 2, None, 3, 4]
    assert document.line_count == 4


def test_layout_of_an_empty_file_has_one_page(tmp_path):
    (tmp_path / "empty.py").write_text("", encoding="utf-8")
    document = exporter.layout_file(tmp_path, "empty.py")
    assert document.pages == [[]]
    assert document.line_count == 0


def test_pdf_is_written_with_the_planned_page_count(built_pdf):
    output, documents, reader = built_pdf
    assert output.read_bytes().startswith(b"%PDF")
    code_pages = sum(len(document.pages) for document in documents)
    contents_pages = len(reader.pages) - code_pages
    assert contents_pages >= 1
    total = len(reader.pages)
    assert f"Page {total} of {total}" in reader.pages[-1].extract_text()


def test_pdf_has_a_heading_and_numbered_lines_for_every_file(built_pdf):
    _, documents, reader = built_pdf
    page_index = len(reader.pages) - sum(len(document.pages) for document in documents)
    for document in documents:
        first_page = reader.pages[page_index].extract_text()
        assert first_page.lstrip().startswith(document.path), document.path
        if document.line_count:
            first_line = next(row.text for row in document.pages[0] if row.number == 1).strip()
            assert re.search(r"(^|\n)\s*1\s", first_page), document.path
            assert first_line[:40] in first_page, document.path
        page_index += len(document.pages)


def test_contents_page_lists_every_file(built_pdf):
    _, documents, reader = built_pdf
    contents_pages = len(reader.pages) - sum(len(document.pages) for document in documents)
    contents = "".join(reader.pages[index].extract_text() for index in range(contents_pages))
    for document in documents:
        assert document.path in contents


def test_pdf_has_a_bookmark_per_file(built_pdf):
    _, documents, reader = built_pdf
    assert [entry.title for entry in reader.outline] == [document.path for document in documents]
