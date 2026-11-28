"""SPEC Section 6 item 7: the Cengel & Boles ideal jet-propulsion example.

TODO(SPEC 6.7): skipped until the textbook numbers are filled in to TEXTBOOK_CASE in
analysis/textbook_case.py. SPEC Section 6 item 7 still holds placeholders, and
textbook numbers are never invented. Once the case is filled in, this test runs
with no other changes.
"""

import pytest

from analysis import validation
from analysis.textbook_case import TEXTBOOK_CASE


@pytest.mark.skipif(
    TEXTBOOK_CASE is None,
    reason="TODO(SPEC 6.7): textbook numbers not filled in yet (analysis/textbook_case.py)",
)
def test_textbook_reference_case():
    result = validation.check_textbook_case(TEXTBOOK_CASE)
    assert result.status == validation.PASS, result.tables[0].rows
