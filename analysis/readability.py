"""Flesch-Kincaid reading grade for the Explorer content files (SPEC 14.3).

Implemented directly, with no package. The grade is

    FK grade = 0.39*(words/sentences) + 11.8*(syllables/words) - 15.59

Syllables are counted with the usual vowel-group rules (silent final e, "-ed" and
"-es" endings, a leading y). Rule-based counting is good to about one grade; the
tests use it as a guard on the Explorer text, never to bend the formula.
"""

import re

FK_SENTENCE_WEIGHT = 0.39  # -, grade per word per sentence
FK_SYLLABLE_WEIGHT = 11.8  # -, grade per syllable per word
FK_OFFSET = 15.59  # -, grade offset

WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
VOWEL_GROUP = re.compile(r"[aeiouy]+")
SENTENCE_END = re.compile(r"[.!?]+")
SIBILANT_ES = ("ses", "xes", "zes", "ches", "shes", "ces", "ges")  # "-es" here is its own syllable


def count_syllables(word):
    """Return the estimated number of syllables in one English word (at least 1).

    Rules: words of three letters or fewer have one syllable; a final silent "e"
    ("fire"), a final "-ed" not after t or d ("pushed"), and a final "-es" not after
    a hissing sound ("takes") add nothing; a leading "y" is a consonant; every other
    run of vowels (a, e, i, o, u, y) is one syllable.
    """
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return 0
    if len(word) <= 3:
        return 1
    if word.endswith("es") and not word.endswith(SIBILANT_ES):
        word = word[:-2]
    elif word.endswith("ed") and not word.endswith(("ted", "ded")):
        word = word[:-2]
    elif word.endswith("e") and not (word.endswith("le") and len(word) > 2 and word[-3] not in "aeiouy"):
        word = word[:-1]
    if word.startswith("y"):
        word = word[1:]
    return max(1, len(VOWEL_GROUP.findall(word)))


def strip_markdown(text):
    """Return plain prose from a content-file section.

    Glossary marks keep their shown text ([[term|shown]] -> shown, [[term]] -> term),
    {placeholders} and HTML tags are dropped, Markdown markers are removed, and a
    line that does not end in punctuation (a heading or list item) ends a sentence.
    """
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\{[A-Za-z_][A-Za-z0-9_]*\}", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    lines = []
    for line in text.splitlines():
        line = re.sub(r"^\s*(#+|[-*+]|\d+\.)\s+", "", line)
        line = line.replace("**", "").replace("__", "").replace("*", "").replace("`", "").strip()
        if not line:
            continue
        if not line.endswith((".", "!", "?", ":", ";")):
            line += "."
        lines.append(line)
    return " ".join(lines)


def text_statistics(text):
    """Return (words, sentences, syllables) for plain prose."""
    words = WORD.findall(text)
    sentences = [part for part in SENTENCE_END.split(text) if WORD.search(part)]
    syllables = sum(count_syllables(word) for word in words)
    return len(words), max(len(sentences), 1), syllables


def flesch_kincaid_grade(text, markdown=True):
    """Return the Flesch-Kincaid grade level of a text.

    Inputs:
        text: the text.
        markdown: strip content-file markup first (see strip_markdown).
    Output:
        FK grade [-] (school grade), or 0.0 for a text with no words.
    Equation:
        0.39*(words/sentences) + 11.8*(syllables/words) - 15.59.
    """
    if markdown:
        text = strip_markdown(text)
    words, sentences, syllables = text_statistics(text)
    if words == 0:
        return 0.0
    return FK_SENTENCE_WEIGHT * words / sentences + FK_SYLLABLE_WEIGHT * syllables / words - FK_OFFSET
