"""The K.B. Aerospace identity (SPEC 18.2): one source of design tokens, readable contrast, unchanged science colors."""

import hashlib
import re
import tomllib
from pathlib import Path

import pytest

from ui import style, theme, tokens

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "ui" / "frontend"
LOGO_SHA256 = "e93144d5b75e4bbb7983d9a7edd9ead0b3ccfc20754544fce939f83f3c74f509"
TEXT_MINIMUM = 4.5  # -, WCAG AA contrast for text
WHITE = "#ffffff"
SURFACES = (tokens.PAGE, tokens.SURFACE, tokens.SURFACE_RAISED)
INTERFACE_FILES = [ROOT / "app.py", *(ROOT / "ui").glob("*.py"), *(ROOT / "ui" / "pages").glob("*.py"), *(FRONTEND / name for name in (
    "hangar.js", "flight.js", "flight_hud.js", "flight_world.js", "engine_diagram.js", "live_charts.js", "combustor.js", "slots.js"))]
OLD_ACCENTS = ("#ff7a2f", "#f2631c", "0xf2631c", "#22161e", "#fff4e2", "bahnschrift")  # Test Flight's look before SPEC 18


def luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(one, other):
    light, dark = sorted((luminance(one), luminance(other)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_the_contrast_formula_matches_its_known_ends():
    assert contrast("#000000", WHITE) == pytest.approx(21.0)
    assert contrast("#777777", "#777777") == pytest.approx(1.0)


@pytest.mark.parametrize("surface", SURFACES)
@pytest.mark.parametrize("ink", [tokens.INK_PRIMARY, tokens.INK_SECONDARY, tokens.INK_MUTED, tokens.GOLD, theme.STATUS_GOOD])
def test_text_is_readable_on_every_surface(ink, surface):
    assert contrast(ink, surface) >= TEXT_MINIMUM


@pytest.mark.parametrize("surface", [tokens.CARDINAL, tokens.CARDINAL_BRIGHT, tokens.CARDINAL_DEEP])
def test_white_text_is_readable_on_cardinal(surface):
    assert contrast(WHITE, surface) >= TEXT_MINIMUM
    assert contrast(tokens.INK_PRIMARY, surface) >= TEXT_MINIMUM


def test_the_brand_colors_are_the_requested_ones():
    assert (tokens.CARDINAL, tokens.GOLD) == ("#990000", "#ffcc00")


def test_streamlit_config_repeats_the_tokens():
    colors = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
    assert colors["primaryColor"] == tokens.GOLD
    assert colors["backgroundColor"] == tokens.PAGE
    assert colors["secondaryBackgroundColor"] == tokens.SURFACE_RAISED
    assert colors["textColor"] == tokens.INK_PRIMARY


def test_the_component_page_has_the_same_fonts():
    assert tokens.font_faces("") in (FRONTEND / "index.html").read_text(encoding="utf-8")


def test_brand_colors_are_written_only_in_the_tokens():
    """Everything in the interface reads them from ui/tokens.py. The aircraft's paint repeats two, and must agree."""
    for path in INTERFACE_FILES:
        if path.name != "tokens.py":
            text = path.read_text(encoding="utf-8").lower()
            assert tokens.CARDINAL not in text and tokens.GOLD not in text, path.name
    paint = (FRONTEND / "aircraft.js").read_text(encoding="utf-8")
    assert f'body: "{tokens.CARDINAL}"' in paint and f'gold: "{tokens.GOLD}"' in paint


def test_test_flight_uses_the_shared_look():
    for name in ("flight.js", "flight_hud.js", "flight_world.js"):
        text = (FRONTEND / name).read_text(encoding="utf-8").lower()
        assert not [old for old in OLD_ACCENTS if old in text], name


def test_hidden_style_elements_do_not_take_their_neighbors_with_them():
    """Text that carries its own <style> (the Explorer guide) must stay in the page's flow."""
    assert ':has(style)' not in style.sheet(theme.STATUS_GOOD)
    assert "> style:only-child" in style.sheet(theme.STATUS_GOOD)


def test_the_stylesheet_uses_only_defined_variables():
    sheet = style.sheet(theme.STATUS_GOOD)
    assert set(re.findall(r"var\((--kb-[a-z0-9-]+)\)", sheet)) <= set(tokens.variables())
    assert sheet.count("{") == sheet.count("}")
    for placeholder in ("CONTRAIL", "MARK", "GOOD"):
        assert not re.search(rf"\b{placeholder}\b", sheet)


def test_scientific_colors_did_not_change_with_the_brand():
    """Temperature and T-s colors, data series and status colors are the values from before the redesign."""
    assert theme.TEMPERATURE_STOPS == ((200.0, "#3987e5"), (900.0, "#eb6834"), (1500.0, "#f7b545"), (2100.0, "#fff4e0"))
    assert theme.SERIES == ("#3987e5", "#d95926", "#199e70")
    assert (theme.STATUS_GOOD, theme.STATUS_WARNING, theme.STATUS_CRITICAL) == ("#0ca30c", "#fab219", "#d03b3b")


def test_the_original_logo_is_unchanged():
    assert hashlib.sha256((ROOT / "assets" / "brand" / "kb_logo.png").read_bytes()).hexdigest() == LOGO_SHA256


def test_the_brand_files_and_fonts_are_in_the_repository():
    for name in ("logo_light.png", "logo_dark.png", "logo_small.png", "mark_dark.png", "mark_tail.png", "favicon.png", "mark.svg", "hangar.jpg"):
        assert (FRONTEND / "brand" / name).stat().st_size > 1000, name
    for _, _, name in tokens.FONT_FILES:
        assert (FRONTEND / "fonts" / name).read_bytes()[:4] == b"wOF2", name
    for name in ("OFL-russoone.txt", "OFL-barlow.txt"):
        assert "SIL OPEN FONT LICENSE" in (FRONTEND / "fonts" / name).read_text(encoding="utf-8").upper()


def test_nothing_in_the_shell_is_loaded_from_another_site():
    texts = [style.sheet(theme.STATUS_GOOD)] + [(FRONTEND / name).read_text(encoding="utf-8")
                                                for name in ("index.html", "hangar.js", "aircraft.js", "three_loader.js")]
    for text in texts:
        assert not re.search(r"(?:src|href|url|import|fetch)\W{1,4}(?:https?:)?//", text)
