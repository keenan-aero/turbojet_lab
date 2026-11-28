"""SPEC Section 6 item 7: the Borgnakke & Sonntag (10th ed.) ideal jet-propulsion example.

TODO(SPEC 6.7): skipped until the book's numbers are entered in TEXTBOOK_CASE in
analysis/textbook_case.py (the student fills this in). Textbook numbers are never
invented. Once the case is filled in, this test runs with no other changes.
"""

import pytest

from analysis import validation
from analysis.textbook_case import TEXTBOOK_CASE


@pytest.mark.skipif(
    TEXTBOOK_CASE is None,
    reason="TODO(SPEC 6.7): Borgnakke & Sonntag numbers not entered yet (analysis/textbook_case.py)",
)
def test_textbook_reference_case():
    result = validation.check_textbook_case(TEXTBOOK_CASE)
    assert result.status == validation.PASS, (result.tables[0].rows, result.notes)
