"""Build submission/source_code.pdf from every source file in the repo (SPEC 13.4).

Usage, from any folder:

    python tools/export_code_pdf.py            # writes submission/source_code.pdf
    python tools/export_code_pdf.py --output other.pdf

The PDF opens with a contents page. Each file then starts on a new page under a
heading with its repo-relative path, and every line is numbered. A line too long
for the page continues on the next row, marked "+" in the number column instead of
a number, so the line numbers always match the file.

Files included: every .py, .js and .html file (the engine component is JavaScript and HTML),
requirements.txt, requirements-dev.txt and README.md. They are listed with `git ls-files` (tracked files plus untracked files
that .gitignore does not exclude), so the PDF matches what is pushed to GitHub. If
git is unavailable, the tool walks the folder tree instead.

Needs reportlab (requirements-dev.txt). All paths are relative to the repo root, so
the tool runs the same way on Windows, macOS and Linux.
"""

import argparse
import math
import os
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath

from reportlab.lib.colors import Color
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / "submission" / "source_code.pdf"

DOCUMENT_TITLE = "Jet Engine Test Cell - Source Code"
DOCUMENT_SUBTITLE = "AME 310 Engineering Thermodynamics, USC, Fall 2026"

# Which files count as source, and the order they appear in the PDF.
NAMED_SOURCE_FILES = ("README.md", "requirements.txt", "requirements-dev.txt")
SOURCE_SUFFIXES = (".py", ".js", ".html")  # .html: the browser component's page
TOP_LEVEL_ORDER = ("README.md", "requirements.txt", "requirements-dev.txt", "app.py")
DIRECTORY_ORDER = ("thermo", "ui", "game", "analysis", "realworld", "tools", "tests")
EXCLUDED_DIRECTORIES = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "results", "submission",
                        "deliverables", "reference", "screenshots",  # local folders, never part of the repo
                        "vendor"}  # third-party code (its license is in its own folder)

# Page layout, in PDF points (1/72 inch).
PAGE_WIDTH, PAGE_HEIGHT = letter
MARGIN = 0.6 * inch
HEADER_HEIGHT = 30.0
FOOTER_HEIGHT = 20.0
CODE_FONT = "Courier"
CODE_SIZE = 7.5
CODE_LEADING = 9.2
LINE_NUMBER_DIGITS = 4
GUTTER_PAD = 5.0
HEADING_FONT = "Helvetica-Bold"
HEADING_SIZE = 11.0
BODY_FONT = "Helvetica"
FOOTER_SIZE = 7.5
CONTENTS_SIZE = 9.0
CONTENTS_LEADING = 13.0
TAB_WIDTH = 4
CONTINUATION_MARK = "+"
PDF_ENCODING = "cp1252"  # the WinAnsi character set of the built-in PDF fonts

NUMBER_GRAY = Color(0.45, 0.45, 0.45)
RULE_GRAY = Color(0.75, 0.75, 0.75)
TEXT_BLACK = Color(0.0, 0.0, 0.0)

CODE_TOP = PAGE_HEIGHT - MARGIN - HEADER_HEIGHT
CODE_BOTTOM = MARGIN + FOOTER_HEIGHT
LINES_PER_PAGE = int((CODE_TOP - CODE_BOTTOM) // CODE_LEADING)
CHAR_WIDTH = stringWidth("M", CODE_FONT, CODE_SIZE)  # Courier is monospaced
GUTTER_WIDTH = LINE_NUMBER_DIGITS * CHAR_WIDTH + GUTTER_PAD
CODE_LEFT = MARGIN + GUTTER_WIDTH + GUTTER_PAD
CHARS_PER_ROW = int((PAGE_WIDTH - MARGIN - CODE_LEFT) // CHAR_WIDTH)


@dataclass(frozen=True)
class Row:
    """One printed row: the file line number (None on a continuation row) and its text."""

    number: int | None
    text: str


@dataclass(frozen=True)
class SourceDocument:
    """One source file laid out for printing.

    Fields:
        path: repo-relative path with forward slashes.
        line_count: number of lines in the file.
        pages: rows on each page; one empty page for an empty file.
        replaced_characters: characters the PDF fonts cannot show, printed as <U+XXXX>.
    """

    path: str
    line_count: int
    pages: list[list[Row]]
    replaced_characters: int


def is_source_file(relative_path):
    """Return whether a repo-relative path belongs in the PDF.

    Input:
        relative_path: path relative to the repo root, with forward slashes.
    Output:
        True for .py and .js files, requirements files and README.md outside excluded folders.
    """
    path = PurePosixPath(relative_path)
    if any(part in EXCLUDED_DIRECTORIES for part in path.parts[:-1]):
        return False
    return path.name in NAMED_SOURCE_FILES or path.suffix in SOURCE_SUFFIXES


def _order_key(relative_path):
    """Return the sort key that puts files in reading order.

    Input:
        relative_path: repo-relative path with forward slashes.
    Output:
        Tuple: top-level files first (README, requirements, app.py), then packages in
        DIRECTORY_ORDER with __init__.py first in each folder, then anything else.
    """
    path = PurePosixPath(relative_path)
    if len(path.parts) == 1:
        if path.name in TOP_LEVEL_ORDER:
            return (0, TOP_LEVEL_ORDER.index(path.name), "")
        return (1, 0, path.name)
    top = path.parts[0]
    group = DIRECTORY_ORDER.index(top) if top in DIRECTORY_ORDER else len(DIRECTORY_ORDER)
    folder = str(path.parent)
    return (2, group, folder, path.name != "__init__.py", path.name)


def _git_listed_files(root):
    """List files that git tracks or would track, or None if git is unavailable.

    Input:
        root: repo root folder.
    Output:
        List of repo-relative paths with forward slashes, or None.
    """
    try:
        listing = subprocess.run(
            ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return [name for name in listing.stdout.decode("utf-8").split("\0") if name]


def _walked_files(root):
    """List every file under the root, skipping excluded folders.

    Input:
        root: repo root folder.
    Output:
        List of repo-relative paths with forward slashes.
    """
    files = []
    for folder, subfolders, names in os.walk(root):
        subfolders[:] = [name for name in subfolders if name not in EXCLUDED_DIRECTORIES]  # prune the walk
        files.extend((Path(folder) / name).relative_to(root).as_posix() for name in names)
    return files


def collect_source_files(root=REPO_ROOT):
    """Return the source files to print, in reading order.

    Input:
        root: repo root folder.
    Output:
        List of repo-relative paths with forward slashes. Files that git lists but
        that no longer exist on disk are skipped.
    """
    listed = _git_listed_files(root)
    if listed is None:
        listed = _walked_files(root)
    sources = {name for name in listed if is_source_file(name) and (root / name).is_file()}
    return sorted(sources, key=_order_key)


def printable_text(line):
    """Make one line safe for the built-in PDF fonts.

    Input:
        line: one line of a source file, without its newline.
    Output:
        (text, replaced): tabs expanded to spaces; characters outside the font's
        character set, or control characters, written as <U+XXXX>; and how many
        characters were replaced.
    """
    pieces = []
    replaced = 0
    for character in line.expandtabs(TAB_WIDTH):
        try:
            character.encode(PDF_ENCODING)
            printable = character.isprintable()
        except UnicodeEncodeError:
            printable = False
        if printable:
            pieces.append(character)
        else:
            pieces.append(f"<U+{ord(character):04X}>")
            replaced += 1
    return "".join(pieces), replaced


def wrap_text(text, width=CHARS_PER_ROW):
    """Split a line into rows that fit the page, breaking at the width exactly.

    Code is wrapped at a fixed width, not at spaces, so joining the rows gives back
    the original text.

    Inputs:
        text: one printable line.
        width: characters per row.
    Output:
        List of row strings; [""] for an empty line.
    """
    if not text:
        return [""]
    return [text[start : start + width] for start in range(0, len(text), width)]


def layout_file(root, relative_path):
    """Read one file and split its numbered rows into pages.

    Inputs:
        root: repo root folder.
        relative_path: repo-relative path with forward slashes.
    Output:
        SourceDocument.
    """
    content = (root / relative_path).read_text(encoding="utf-8")
    lines = content.splitlines()
    rows = []
    replaced_total = 0
    for number, line in enumerate(lines, start=1):
        text, replaced = printable_text(line)
        replaced_total += replaced
        for index, segment in enumerate(wrap_text(text)):
            rows.append(Row(number if index == 0 else None, segment))
    pages = [rows[start : start + LINES_PER_PAGE] for start in range(0, len(rows), LINES_PER_PAGE)] or [[]]
    return SourceDocument(relative_path, len(lines), pages, replaced_total)


def contents_rows_per_page():
    """Return how many contents entries fit on one contents page.

    Output:
        Entries per page (the title block takes the top of the first page).
    """
    return int((CODE_TOP - CODE_BOTTOM) // CONTENTS_LEADING) - 4


def _git_revision(root):
    """Describe the commit being printed, or return None if git is unavailable.

    Input:
        root: repo root folder.
    Output:
        Short commit hash, noting uncommitted changes, or None.
    """
    try:
        commit = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"], capture_output=True, check=True, text=True
        ).stdout.strip()
        status = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"], capture_output=True, check=True, text=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return f"{commit} (with uncommitted changes)" if status else commit


def _draw_footer(pdf, page_number, total_pages):
    """Draw the document title and page number at the bottom of the page.

    Inputs:
        pdf: reportlab Canvas.
        page_number, total_pages: 1-based page index and page count.
    """
    pdf.setFont(BODY_FONT, FOOTER_SIZE)
    pdf.setFillColor(NUMBER_GRAY)
    pdf.drawString(MARGIN, MARGIN, DOCUMENT_TITLE)
    pdf.drawRightString(PAGE_WIDTH - MARGIN, MARGIN, f"Page {page_number} of {total_pages}")


def _draw_heading(pdf, text):
    """Draw a page heading with a rule under it.

    Inputs:
        pdf: reportlab Canvas.
        text: heading text.
    """
    baseline = PAGE_HEIGHT - MARGIN - HEADING_SIZE
    pdf.setFont(HEADING_FONT, HEADING_SIZE)
    pdf.setFillColor(TEXT_BLACK)
    pdf.drawString(MARGIN, baseline, text)
    pdf.setStrokeColor(RULE_GRAY)
    pdf.setLineWidth(0.6)
    rule_height = baseline - 6.0
    pdf.line(MARGIN, rule_height, PAGE_WIDTH - MARGIN, rule_height)


def _draw_contents(pdf, documents, first_pages, contents_pages, total_pages, revision):
    """Draw the contents pages: title, build details, and one linked entry per file.

    Inputs:
        pdf: reportlab Canvas.
        documents: list of SourceDocument in print order.
        first_pages: 1-based page where each document starts.
        contents_pages: number of contents pages.
        total_pages: page count of the whole PDF.
        revision: commit description, or None.
    """
    per_page = contents_rows_per_page()
    for page_index in range(contents_pages):
        _draw_heading(pdf, DOCUMENT_TITLE if page_index == 0 else f"{DOCUMENT_TITLE} (contents, continued)")
        y = CODE_TOP - CONTENTS_LEADING
        if page_index == 0:
            pdf.setFont(BODY_FONT, CONTENTS_SIZE)
            pdf.setFillColor(TEXT_BLACK)
            details = f"{DOCUMENT_SUBTITLE}. Generated {date.today().isoformat()}"
            details += f" from commit {revision}." if revision else "."
            pdf.drawString(MARGIN, y, details)
            y -= CONTENTS_LEADING
            pdf.setFillColor(NUMBER_GRAY)
            pdf.drawString(
                MARGIN,
                y,
                f"Long lines continue on the next row, marked '{CONTINUATION_MARK}' in place of a line number.",
            )
            y -= 2.0 * CONTENTS_LEADING
        entries = list(zip(documents, first_pages))[page_index * per_page : (page_index + 1) * per_page]
        for document, first_page in entries:
            pdf.setFont(CODE_FONT, CONTENTS_SIZE)
            pdf.setFillColor(TEXT_BLACK)
            pdf.drawString(MARGIN, y, document.path)
            pdf.setFillColor(NUMBER_GRAY)
            pdf.drawRightString(
                PAGE_WIDTH - MARGIN, y, f"{document.line_count:>5} lines    page {first_page:>3}"
            )
            pdf.linkAbsolute(
                document.path,
                _bookmark_key(document.path),
                Rect=(MARGIN, y - 2.0, PAGE_WIDTH - MARGIN, y + CONTENTS_SIZE),
            )
            y -= CONTENTS_LEADING
        _draw_footer(pdf, page_index + 1, total_pages)
        pdf.showPage()


def _bookmark_key(relative_path):
    """Return the PDF destination name for a file's first page.

    Input:
        relative_path: repo-relative path.
    Output:
        Destination name string.
    """
    return "file:" + relative_path


def _draw_document(pdf, document, first_page, total_pages):
    """Draw one file: a heading on every page, numbered rows, and a gutter rule.

    Inputs:
        pdf: reportlab Canvas.
        document: SourceDocument.
        first_page: 1-based page number of its first page.
        total_pages: page count of the whole PDF.
    """
    key = _bookmark_key(document.path)
    for page_index, rows in enumerate(document.pages):
        if page_index == 0:
            pdf.bookmarkPage(key)
            pdf.addOutlineEntry(document.path, key, level=0)
            _draw_heading(pdf, document.path)
        else:
            _draw_heading(pdf, f"{document.path} (continued)")

        pdf.setStrokeColor(RULE_GRAY)
        pdf.setLineWidth(0.4)
        rule_x = MARGIN + GUTTER_WIDTH
        rule_bottom = CODE_TOP - CODE_LEADING * (max(len(rows), 1) + 0.5)  # just below the last row
        pdf.line(rule_x, CODE_TOP, rule_x, rule_bottom)

        if not rows:
            pdf.setFont(BODY_FONT, CODE_SIZE)
            pdf.setFillColor(NUMBER_GRAY)
            pdf.drawString(CODE_LEFT, CODE_TOP - CODE_LEADING, "(empty file)")
        y = CODE_TOP - CODE_LEADING
        for row in rows:
            pdf.setFont(CODE_FONT, CODE_SIZE)
            pdf.setFillColor(NUMBER_GRAY)
            label = str(row.number) if row.number is not None else CONTINUATION_MARK
            pdf.drawRightString(MARGIN + GUTTER_WIDTH - GUTTER_PAD, y, label)
            pdf.setFillColor(TEXT_BLACK)
            pdf.drawString(CODE_LEFT, y, row.text)
            y -= CODE_LEADING
        _draw_footer(pdf, first_page + page_index, total_pages)
        pdf.showPage()


def build_pdf(output=DEFAULT_OUTPUT, root=REPO_ROOT):
    """Write the source-code PDF.

    Inputs:
        output: path of the PDF to write; its folder is created if needed.
        root: repo root folder.
    Output:
        List of SourceDocument that were printed, in order.
    """
    documents = [layout_file(root, name) for name in collect_source_files(root)]
    contents_pages = max(1, math.ceil(len(documents) / contents_rows_per_page()))
    first_pages = []
    next_page = contents_pages + 1
    for document in documents:
        first_pages.append(next_page)
        next_page += len(document.pages)
    total_pages = next_page - 1

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(output), pagesize=letter)
    pdf.setTitle(DOCUMENT_TITLE)
    pdf.setSubject(DOCUMENT_SUBTITLE)
    _draw_contents(pdf, documents, first_pages, contents_pages, total_pages, _git_revision(root))
    for document, first_page in zip(documents, first_pages):
        _draw_document(pdf, document, first_page, total_pages)
    pdf.save()
    return documents


def main(argv=None):
    """Command-line entry point.

    Input:
        argv: argument list, or None to read the command line.
    Output:
        Process exit code (0 on success).
    """
    parser = argparse.ArgumentParser(description="Build the source-code PDF for submission.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="PDF path to write")
    arguments = parser.parse_args(argv)

    documents = build_pdf(arguments.output)
    pages = sum(len(document.pages) for document in documents)
    lines = sum(document.line_count for document in documents)
    print(f"Wrote {arguments.output}: {len(documents)} files, {lines} lines, {pages} code pages.")
    for document in documents:
        if document.replaced_characters:
            print(f"  note: {document.path} has {document.replaced_characters} character(s) shown as <U+XXXX>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
