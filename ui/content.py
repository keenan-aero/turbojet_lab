"""Teaching text from the content/ files (SPEC 14.2).

All prose the app teaches with lives in content/ so it can be edited without
touching code:
 - content/levels.md, and content/<level>/<name>.md for each level's pages. A file
   is a set of sections, each starting with a "## key" line.
 - content/glossary.yaml: one entry per term, with a definition for each level and,
   for parts of the engine, the friendly Explorer name.

Inside a section, [[term]] or [[term|shown text]] marks a glossary word: on the
page it gets a hover (or tap) definition for the current level. {name} is a
placeholder for a number the page computes. Reading only (files are never written).
"""

import functools
import html
import re
from pathlib import Path

import yaml

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content"
GLOSSARY_FILE = CONTENT_DIR / "glossary.yaml"
LEVEL_FIELDS = ("explorer", "pilot", "engineer")

SECTION_HEADING = re.compile(r"^## +(\S+)\s*$")
GLOSSARY_MARK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def parse_sections(text):
    """Split a content file into {key: text} at its "## key" lines.

    Text before the first heading and HTML comments are ignored; each section is
    stripped of surrounding blank lines.
    """
    sections = {}
    key = None
    lines = []
    for line in COMMENT.sub("", text).splitlines():
        match = SECTION_HEADING.match(line)
        if match:
            if key is not None:
                sections[key] = "\n".join(lines).strip()
            key, lines = match.group(1), []
        elif key is not None:
            lines.append(line)
    if key is not None:
        sections[key] = "\n".join(lines).strip()
    return sections


def content_path(name, level=None):
    """Return the path of a content file: content/<level>/<name>.md, or content/<name>.md."""
    folder = CONTENT_DIR / level if level else CONTENT_DIR
    return folder / f"{name}.md"


@functools.lru_cache(maxsize=None)
def sections(name, level=None):
    """Return the {key: text} sections of a content file (read once per server)."""
    return parse_sections(content_path(name, level).read_text(encoding="utf-8"))


def section(name, key, level=None):
    """Return one section's text."""
    return sections(name, level)[key]


@functools.lru_cache(maxsize=None)
def glossary():
    """Return the glossary: {key: entry dict} with term, definitions per level, optional explorer_name."""
    return yaml.safe_load(GLOSSARY_FILE.read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=None)
def _lookup_table():
    """Return {lower-case key, term or alias: glossary key}."""
    table = {}
    for key, entry in glossary().items():
        for name in [key, entry["term"], *entry.get("aliases", [])]:
            table[name.lower()] = key
    return table


def find_term(name):
    """Return the glossary key for a term, its key or an alias (any case), or None."""
    return _lookup_table().get(name.strip().lower())


def definition(term, level):
    """Return a term's definition for a level (falls back to the Engineer one)."""
    entry = glossary()[find_term(term) or term]
    return entry.get(level or "engineer") or entry["engineer"]


def help_text(term, level):
    """Return a widget tooltip: the term's definition for the level."""
    return definition(term, level)


def part_name(term, level):
    """Return how a level names an engine part: "The Squeezer (compressor)" for Explorer, else the term."""
    entry = glossary()[find_term(term) or term]
    if level == "explorer" and entry.get("explorer_name"):
        return f"{entry['explorer_name']} ({entry['term']})"
    return entry["term"]


def glossary_marks(text):
    """Return the terms of every [[term]] mark in a text."""
    return [match.group(1).strip() for match in GLOSSARY_MARK.finditer(text)]


def placeholders(text):
    """Return the names of every {placeholder} in a text."""
    return PLACEHOLDER.findall(text)


def fill(text, values=None):
    """Replace each {name} with values[name]; unknown placeholders are left as they are."""
    values = values or {}
    return PLACEHOLDER.sub(lambda match: str(values.get(match.group(1), match.group(0))), text)


def _tooltip(match, level):
    """Return the hover/tap HTML for one glossary mark (plain text if the term is unknown)."""
    term, shown = match.group(1).strip(), (match.group(2) or match.group(1)).strip()
    key = find_term(term)
    if key is None:
        return html.escape(shown)
    tip = html.escape(definition(key, level), quote=True)
    return f'<span class="tc-gloss" tabindex="0" data-tip="{tip}">{html.escape(shown)}</span>'


def plain(text, values=None):
    """Return a section as plain text: glossary marks become their shown words, and
    Markdown emphasis, link and heading marks are removed (for the drawing's panels
    and for reading aloud)."""
    words = GLOSSARY_MARK.sub(lambda match: (match.group(2) or match.group(1)).strip(), fill(text, values))
    words = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", words)
    words = re.sub(r"(\*\*|__|\*|`)", "", words)
    words = re.sub(r"^#+\s*", "", words, flags=re.MULTILINE)
    return re.sub(r"[ \t]+", " ", words).strip()


def render(text, level, values=None):
    """Return a section as Markdown with glossary tooltips and filled placeholders.

    Inputs:
        text: section text.
        level: "explorer", "pilot" or "engineer" (chooses the definitions).
        values: {placeholder: value} for the computed numbers.
    Output:
        Markdown with inline HTML; draw it with st.markdown(..., unsafe_allow_html=True).
    """
    return GLOSSARY_MARK.sub(lambda match: _tooltip(match, level), fill(text, values))
