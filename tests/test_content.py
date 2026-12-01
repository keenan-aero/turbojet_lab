"""Tests for the content files, the glossary and the reading-level check (SPEC 14.2, 14.3, 14.9)."""

import html
import re
from pathlib import Path

import pytest

from analysis.readability import count_syllables, flesch_kincaid_grade, strip_markdown, text_statistics
from ui import content, levels

EXPLORER_GRADE_LIMIT = 5.0  # SPEC 14.3: grade 4-5 reading level, checked as "grade 5 or below"
CONTENT_DIR = content.CONTENT_DIR
MARKDOWN_FILES = sorted(CONTENT_DIR.rglob("*.md"))
EXPLORER_FILES = sorted((CONTENT_DIR / "explorer").rglob("*.md"))  # includes parts/


# --- The reading-level formula ----------------------------------------------------------------


@pytest.mark.parametrize("word, syllables", [
    ("the", 1), ("air", 1), ("fire", 1), ("engine", 2), ("turbine", 2), ("compressor", 3), ("combustor", 3),
    ("pushes", 2), ("pushed", 1), ("wanted", 2), ("bottle", 2), ("squeezed", 1), ("squeezer", 2), ("energy", 3),
    ("you", 1), ("activity", 4), ("temperature", 4),
])
def test_syllable_counts_of_common_words(word, syllables):
    assert count_syllables(word) == syllables


def test_flesch_kincaid_matches_hand_calculations():
    # 6 words, 1 sentence, 6 syllables: 0.39*6 + 11.8*1 - 15.59
    assert flesch_kincaid_grade("The cat sat on the mat.") == pytest.approx(0.39 * 6 + 11.8 - 15.59)
    # 8 words, 2 sentences, 11 syllables (com-pres-sor 3, squeez-es 2)
    assert text_statistics("The compressor squeezes the air. It gets hot.") == (8, 2, 11)
    assert flesch_kincaid_grade("The compressor squeezes the air. It gets hot.") == pytest.approx(
        0.39 * 8 / 2 + 11.8 * 11 / 8 - 15.59
    )
    assert flesch_kincaid_grade("") == 0.0


def test_markdown_is_stripped_to_the_words_a_reader_sees():
    text = "## heading\n[[compressor|The Squeezer]] packs {count} air into [[turbine]]s\n- a list item"
    plain = strip_markdown(text)
    assert "The Squeezer packs" in plain and "turbines" in plain
    assert "{count}" not in plain and "[[" not in plain and "##" not in plain
    assert plain.count(".") == 3  # every line ends a sentence


# --- Explorer reading level (SPEC 14.3 and 14.9) -------------------------------------------------------


@pytest.mark.parametrize("path", EXPLORER_FILES, ids=lambda path: path.name)
def test_every_explorer_file_reads_at_grade_5_or_below(path):
    prose = "\n".join(content.parse_sections(path.read_text(encoding="utf-8")).values())
    assert flesch_kincaid_grade(prose) <= EXPLORER_GRADE_LIMIT


def test_explorer_level_card_reads_at_grade_5_or_below():
    words = content.sections("levels")
    prose = "\n".join(text for key, text in words.items() if key.startswith("explorer."))
    assert flesch_kincaid_grade(prose) <= EXPLORER_GRADE_LIMIT


@pytest.mark.parametrize("term", sorted(content.glossary()))
def test_every_explorer_definition_reads_at_grade_5_or_below(term):
    assert flesch_kincaid_grade(content.glossary()[term]["explorer"]) <= EXPLORER_GRADE_LIMIT


# --- Glossary -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("term", sorted(content.glossary()))
def test_every_glossary_term_has_a_definition_for_each_level(term):
    entry = content.glossary()[term]
    assert isinstance(entry["term"], str) and entry["term"]
    for level in levels.LEVEL_KEYS:
        assert isinstance(entry[level], str) and len(entry[level]) > 10, level


def test_glossary_names_and_aliases_are_unique():
    seen = {}
    for key, entry in content.glossary().items():
        for name in [key, entry["term"], *entry.get("aliases", [])]:
            assert seen.setdefault(name.lower(), key) == key, f"{name!r} names both {seen[name.lower()]} and {key}"


@pytest.mark.parametrize("path", MARKDOWN_FILES, ids=lambda path: str(path.relative_to(CONTENT_DIR)))
def test_every_glossary_mark_names_a_term(path):
    for mark in content.glossary_marks(path.read_text(encoding="utf-8")):
        assert content.find_term(mark) is not None, f"[[{mark}]] in {path.name}"


def test_render_turns_marks_into_tooltips_and_fills_placeholders():
    rendered = content.render("The [[compressor|Squeezer]] squeezes {n} times. [[no such term]].", "explorer",
                              {"n": 12})
    definition = html.escape(content.definition("compressor", "explorer"), quote=True)
    assert f'<span class="tc-gloss" tabindex="0" data-tip="{definition}">Squeezer</span>' in rendered
    assert "squeezes 12 times" in rendered
    assert "no such term" in rendered and rendered.count("tc-gloss") == 1  # unknown terms stay plain text
    assert content.fill("{a} and {b}", {"a": 1}) == "1 and {b}"


def test_definitions_follow_the_level():
    assert content.definition("thrust", "explorer") != content.definition("thrust", "engineer")
    assert content.part_name("compressor", "explorer") == "The Squeezer (compressor)"
    assert content.part_name("compressor", "pilot") == "compressor"


# --- Content files -------------------------------------------------------------------------------------------


def test_sections_are_split_at_their_headings():
    sections = content.parse_sections("<!-- note -->\nignored\n## one\nfirst\n\n## two.part\nsecond\nline\n")
    assert sections == {"one": "first", "two.part": "second\nline"}


def test_every_level_has_its_card_text_and_page_cards():
    words = content.sections("levels")
    for level in levels.LEVEL_KEYS:
        for field in ("name", "tagline", "audience"):
            assert words[f"{level}.{field}"], (level, field)
    for level in (levels.EXPLORER, levels.PILOT):
        home = content.sections("home", level)
        for key in levels.LEVEL_PAGES[level]:
            if key != "home":
                assert home[f"card.{key}.title"] and home[f"card.{key}.text"], (level, key)
    engineer = content.sections("home", levels.ENGINEER)
    assert all(engineer[f"card.{key}"] for key in levels.ENGINEER_MENU_CARDS)


def test_content_files_are_utf8_and_the_app_only_reads_them():
    for path in CONTENT_DIR.rglob("*"):
        if path.is_file():
            path.read_text(encoding="utf-8")
    source = Path(content.__file__).read_text(encoding="utf-8")
    assert not re.search(r"write_text|open\([^)]*['\"]w", source)
