"""The app's stylesheet (SPEC 18.2 and 18.3): Streamlit's elements in the K.B. Aerospace look.

Built from the design tokens only. Selectors use Streamlit's data-testid names and the
st-key-... class of keyed containers, which Streamlit 1.44 and 1.67 share; where the two
versions build an element differently, both forms are listed.
"""

from urllib.parse import quote

from ui import tokens

COMPONENT = "component/ui.tc_component.tc/"  # where Streamlit serves ui/frontend/, relative to every page


def contrail(color=tokens.GOLD):
    """Return the logo's contrail as a CSS background image."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 12" preserveAspectRatio="none">'
           f'<path d="{tokens.CONTRAIL}" fill="{color}"/></svg>')
    return f"url('data:image/svg+xml,{quote(svg)}')"


def brand_url(name):
    """Return the address of a brand file (ui/frontend/brand/) for the page."""
    return f"{COMPONENT}brand/{name}"


BASE = """
html { color-scheme: dark; }
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp button, .stApp textarea, .stApp td, .stApp th,
.stApp [data-testid="stMarkdownContainer"], [data-testid="stPopoverBody"] p, [data-testid="stPopoverBody"] button,
[data-testid="stTooltipContent"] p { font-family: var(--kb-text); }
.stApp [data-testid="stIconMaterial"] { font-family: "Material Symbols Rounded" !important; }
.stApp { background: radial-gradient(1200px 620px at 78% -12%, rgba(153, 0, 0, 0.16), transparent 70%), var(--kb-page); color: var(--kb-ink); }
.stApp h1, .stApp h2, .stApp h3 { font-family: var(--kb-display); font-weight: 400; letter-spacing: 0.01em; color: var(--kb-ink); }
.stApp h1 { font-size: clamp(1.6rem, 2.6vw, 2.35rem); line-height: 1.1; padding: 0 0 0.9rem; font-style: italic; text-transform: uppercase;
  background: CONTRAIL left calc(100% - 2px) / min(300px, 70%) 9px no-repeat; }
.stApp h2 { font-size: 1.35rem; padding: 0.9rem 0 0.35rem; }
.stApp h3 { font-size: 1.12rem; padding: 0.7rem 0 0.3rem; }
.stApp a { color: var(--kb-gold); text-underline-offset: 3px; }
.stApp hr { border: 0 !important; height: 9px !important; background: CONTRAIL left / min(420px, 100%) 100% no-repeat; opacity: 0.8; margin: 1.1rem 0; }
.stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] p { color: var(--kb-ink-2); opacity: 1; }
.stApp *:focus-visible { outline: 3px solid var(--kb-gold); outline-offset: 2px; }

/* Streamlit's own chrome. The status widget stays in the page, so "running" is still announced. */
[data-testid="stHeader"] { height: 0; min-height: 0; visibility: hidden; }
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer { display: none !important; }
/* Pieces with no place of their own in the page must not leave a gap in it */
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:has(.st-key-kb_bar), [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:has(.st-key-kb_splash), .st-key-kb_splash,
[data-testid="stMainBlockContainer"] .stElementContainer:has([data-testid="stMarkdownContainer"] > style:only-child) { position: absolute; width: 0; height: 0; }
[data-testid="stMainBlockContainer"] { padding: calc(var(--kb-bar) + 1.1rem) clamp(1rem, 2.6vw, 2.6rem) 1.5rem; max-width: 1760px; }
"""

BAR = """
/* Top bar */
.st-key-kb_bar { position: fixed; top: 0; left: 0; right: 0; width: 100% !important; max-width: none; z-index: 999990; height: var(--kb-bar);
  flex-direction: row !important; flex-wrap: nowrap !important; align-items: center; gap: 0.2rem !important; padding: 0 clamp(0.75rem, 2vw, 1.6rem);
  background: rgba(11, 11, 13, 0.94); border-bottom: 1px solid var(--kb-grid); backdrop-filter: blur(8px); overflow: visible; }
.st-key-kb_bar > div { width: auto !important; flex: 0 0 auto !important; min-width: 0; }
.st-key-kb_bar::after { content: ""; position: absolute; left: 0; bottom: -5px; height: 8px; width: min(520px, 60%); pointer-events: none;
  background: CONTRAIL left / 100% 100% no-repeat; }
.st-key-kb_bar [data-testid="stPageLink-NavLink"] { min-height: 44px; padding: 0 0.8rem; background: transparent; border-radius: var(--kb-radius);
  position: relative; transition: background var(--kb-fast); display: flex; align-items: center; }
.st-key-kb_bar [data-testid="stPageLink-NavLink"]:hover { background: var(--kb-raised); }
.st-key-kb_bar [data-testid="stPageLink-NavLink"] p { font-weight: 600; font-size: 0.98rem; white-space: nowrap; color: var(--kb-ink); }
.st-key-kb_mark [data-testid="stPageLink-NavLink"] { padding-left: 78px; padding-right: 1rem; background: MARK 4px center / 66px auto no-repeat; }
.st-key-kb_mark [data-testid="stIconMaterial"] { display: none; }
.st-key-kb_mark [data-testid="stPageLink-NavLink"]:hover { background: var(--kb-raised) MARK 4px center / 66px auto no-repeat; }
.st-key-kb_mark [data-testid="stPageLink-NavLink"] p { font-family: var(--kb-display); font-style: italic; font-size: 1rem; text-transform: uppercase; }
div[class*="st-key-kb_on_"] [data-testid="stPageLink-NavLink"] { background: var(--kb-cardinal); }
div[class*="st-key-kb_on_"] [data-testid="stPageLink-NavLink"]:hover { background: var(--kb-cardinal-bright); }
.st-key-kb_bar div[class*="st-key-kb_on_"] [data-testid="stPageLink-NavLink"]::after { content: ""; position: absolute; left: 6px; right: 4px; bottom: 2px;
  height: 6px; background: CONTRAIL left / 100% 100% no-repeat; }
.st-key-kb_bar [data-testid="stPopover"] button, .st-key-kb_bar [data-testid="stPopoverButton"] { min-height: 44px; background: transparent; border: 0;
  clip-path: none; font-weight: 600; }
.st-key-kb_bar [data-testid="stPopover"] button:hover { background: var(--kb-raised); }
.st-key-kb_bar > div.st-key-kb_engine, .st-key-kb_bar > div:has(.st-key-kb_engine) { margin-left: auto; }
.st-key-kb_bar:not(:has(.st-key-kb_engine)) > div:has(.st-key-kb_level) { margin-left: auto; }
.st-key-kb_engine [data-testid="stPopover"] button { border: 1px solid var(--kb-line); border-radius: var(--kb-radius); padding: 0 0.8rem; }
.st-key-kb_engine button p { max-width: 20rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.st-key-kb_engine button p strong { color: var(--kb-gold); font-variant-numeric: tabular-nums; }
.st-key-kb_bar .st-key-kb_wide { flex-direction: row !important; flex-wrap: nowrap !important; align-items: center; gap: 0.15rem !important; width: auto !important; }
.st-key-kb_bar .st-key-kb_wide > div { width: auto !important; flex: 0 0 auto !important; }
.st-key-kb_small { display: none !important; }
/* The level selector: a radio group drawn as one segmented control */
.st-key-level_choice [role="radiogroup"], .st-key-kb_bar [data-testid="stRadio"] [role="radiogroup"] { gap: 0; background: var(--kb-raised); border-radius: var(--kb-radius); padding: 3px; flex-wrap: nowrap; }
.st-key-kb_bar [data-testid="stRadio"] label { margin: 0; padding: 0 0.75rem; min-height: 38px; border-radius: 4px; display: flex; align-items: center; cursor: pointer; transition: background var(--kb-fast); }
.st-key-kb_bar [data-testid="stRadio"] [data-testid="stWidgetLabel"], .st-key-kb_bar [data-testid="stRadioOption"] > div > div:first-child { display: none; }
.st-key-kb_bar [data-testid="stRadio"] label > div:first-child:not(:last-child) { position: absolute; opacity: 0; width: 0; }
.st-key-kb_bar [data-testid="stRadio"] label > span:first-child { position: absolute; opacity: 0; width: 0; }
.st-key-kb_bar [data-testid="stRadio"] label p { font-weight: 600; font-size: 0.92rem; color: var(--kb-ink-2); }
.st-key-kb_bar [data-testid="stRadio"] label:hover p { color: var(--kb-ink); }
.st-key-kb_bar [data-testid="stRadio"] label:has(input:checked) { background: var(--kb-cardinal); }
.st-key-kb_bar [data-testid="stRadio"] label:has(input:checked) p { color: #fff; }
.st-key-kb_bar [data-testid="stRadio"] label:has(input:focus-visible) { outline: 3px solid var(--kb-gold); }
/* While the script runs, a contrail flies along the bar */
.stApp[data-test-script-state="running"] .st-key-kb_bar::before { content: ""; position: absolute; left: 0; bottom: -1px; height: 3px; width: 26%;
  background: linear-gradient(90deg, transparent, var(--kb-gold)); animation: kb-fly 1.1s 0.5s infinite var(--kb-ease) backwards; }
@keyframes kb-fly { from { transform: translateX(-100%); } to { transform: translateX(400%); } }
"""

ELEMENTS = """
/* Pages arrive with a short fade */
div[class*="st-key-kb_page_"] { animation: kb-in var(--kb-slow) var(--kb-ease); }
@keyframes kb-in { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }

/* Buttons */
:is(.stApp, [data-testid="stPopoverBody"]) .stButton button, .stApp [data-testid="stDownloadButton"] button, .stApp [data-testid="stPopover"] button { min-height: 44px; border-radius: var(--kb-radius);
  border: 1px solid var(--kb-line); background: var(--kb-raised); color: var(--kb-ink); transition: background var(--kb-fast), border-color var(--kb-fast), transform var(--kb-fast); }
:is(.stApp, [data-testid="stPopoverBody"]) .stButton button p { font-weight: 600; }
:is(.stApp, [data-testid="stPopoverBody"]) .stButton button:hover:not(:disabled), .stApp [data-testid="stPopover"] button:hover { border-color: var(--kb-gold); color: var(--kb-ink); background: var(--kb-raised); }
:is(.stApp, [data-testid="stPopoverBody"]) .stButton button:active:not(:disabled) { transform: translateY(1px); }
:is(.stApp, [data-testid="stPopoverBody"]) .stButton button[kind="primary"], :is(.stApp, [data-testid="stPopoverBody"]) .stButton button[data-testid="stBaseButton-primary"] { background: var(--kb-cardinal); border-color: var(--kb-cardinal); color: #fff; }
:is(.stApp, [data-testid="stPopoverBody"]) .stButton button[kind="primary"]:hover:not(:disabled), :is(.stApp, [data-testid="stPopoverBody"]) .stButton button[data-testid="stBaseButton-primary"]:hover:not(:disabled) { background: var(--kb-cardinal-bright); border-color: var(--kb-gold); color: #fff; }
:is(.stApp, [data-testid="stPopoverBody"]) .stButton button:disabled { background: var(--kb-surface); border-color: var(--kb-grid); color: var(--kb-ink-3); }

[data-testid="stPopoverBody"] [data-testid="stVerticalBlock"] { gap: 0.3rem; }
[data-testid="stPopoverBody"] [data-testid="stPageLink-NavLink"] { min-height: 44px; }

/* Cards: bordered containers, readings, expanders, notices */
.stApp [data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) { border-radius: var(--kb-radius-l); }
.stApp [data-testid="stMetric"] { padding: 0.7rem 0.9rem 0.6rem; background: var(--kb-surface); border-radius: var(--kb-radius); border-left: 3px solid var(--kb-cardinal); }
.stApp [data-testid="stMetricValue"] { font-family: var(--kb-text); font-weight: 600; font-size: 1.65rem; font-variant-numeric: tabular-nums; color: var(--kb-ink); }
.stApp [data-testid="stMetricLabel"] p { color: var(--kb-ink-2); font-weight: 500; }
.stApp [data-testid="stMetricDelta"], .stApp [data-testid="stMetricDelta"] * { white-space: normal; overflow: visible; text-overflow: clip; height: auto; }
.stApp div[class*="st-key-kb_key_"] [data-testid="stMetric"] { border-left-color: var(--kb-gold); }
.stApp div[class*="st-key-kb_key_"] [data-testid="stMetricValue"] { color: var(--kb-gold); font-size: 2rem; }
.stApp [data-testid="stExpander"] details { background: var(--kb-surface); border: 1px solid var(--kb-grid); border-radius: var(--kb-radius); }
.stApp [data-testid="stExpander"] summary:hover { color: var(--kb-gold); }
.stApp [data-testid="stAlert"] > div { border-radius: var(--kb-radius); }
.stApp [data-testid="stAlert"] p { color: var(--kb-ink); }

/* Radio buttons: a ring that can be seen on a dark page */
.stApp [data-testid="stMainBlockContainer"] [data-testid="stRadio"] label:not(:has(input:checked)) > div:first-child:not(:last-child),
.stApp [data-testid="stMainBlockContainer"] [data-testid="stRadioOption"]:not(:has(input:checked)) > div > div:first-child:not(:last-child) { box-shadow: 0 0 0 1px var(--kb-ink-3); border-radius: 50%; }

/* Tabs: the active one carries the contrail */
.stApp [data-baseweb="tab-list"], .stApp [data-testid="stTabs"] [role="tablist"] { gap: 0.15rem; border-bottom: 1px solid var(--kb-grid); overflow-x: auto; }
.stApp [data-testid="stTabs"] [role="tab"] { min-height: 44px; padding: 0 0.95rem; border-radius: var(--kb-radius) var(--kb-radius) 0 0; transition: background var(--kb-fast); }
.stApp [data-testid="stTabs"] [role="tab"] p { font-weight: 600; font-size: 0.98rem; color: var(--kb-ink-2); }
.stApp [data-testid="stTabs"] [role="tab"]:hover { background: var(--kb-raised); }
.stApp [data-testid="stTabs"] [role="tab"][aria-selected="true"] { background: CONTRAIL left calc(100% - 1px) / 100% 7px no-repeat; }
.stApp [data-testid="stTabs"] [role="tab"][aria-selected="true"] p { color: var(--kb-ink); }
.stApp [data-baseweb="tab-highlight"], .stApp [data-baseweb="tab-border"], .stApp [data-testid="stTabs"] .react-aria-SelectionIndicator { display: none; }

/* The side panel beside a main visual area (ui/shell.py workspace) */
[data-testid="stColumn"]:has([class*="st-key-kb_side"]) { position: sticky; top: calc(var(--kb-bar) + 1rem); align-self: flex-start; max-height: calc(100vh - var(--kb-bar) - 2rem);
  overflow-y: auto; scrollbar-width: thin; padding: 0.9rem 1rem 1rem; background: var(--kb-surface); border: 1px solid var(--kb-grid); border-radius: var(--kb-radius-l); }
[class*="st-key-kb_side"] [data-testid="stTabs"] [role="tab"] { padding: 0 0.6rem; }

/* Grids of equal cards (ui/layout.py) */
div[class*="st-key-kb_grid_"], div[class*="st-key-kb_wide_"] { display: grid !important; grid-template-columns: repeat(auto-fill, minmax(min(290px, 100%), 1fr)); gap: 0.9rem !important; align-items: stretch; }
div[class*="st-key-kb_wide_"] { grid-template-columns: repeat(auto-fit, minmax(min(430px, 100%), 1fr)); }
div[class*="st-key-kb_grid_"] > div, div[class*="st-key-kb_wide_"] > div { width: 100% !important; min-width: 0; display: flex; flex-direction: column; }
:is(div[class*="st-key-kb_grid_"], div[class*="st-key-kb_wide_"]) > div > div:not([class*="st-key"]):has(> [class*="st-key-kb_panel_"]) { flex: 1; display: flex; flex-direction: column; }
div[class*="st-key-kb_panel_"] { flex: 1 1 auto; padding: 1rem 1.1rem 1.05rem; background: var(--kb-surface); border: 1px solid var(--kb-grid); border-radius: var(--kb-radius-l);
  gap: 0.55rem !important; transition: border-color var(--kb-fast); }
div[class*="st-key-kb_panel_"]:hover { border-color: var(--kb-line); }
div[class*="st-key-kb_panel_"] h3 { padding: 0 0 0.1rem; }
div[class*="st-key-kb_panel_"] > div:last-child:has(.stButton) { margin-top: auto; }
.kb-chip { display: inline-block; padding: 0.12rem 0.6rem; border-radius: 999px; border: 1px solid var(--kb-line); font-size: 0.9rem; font-weight: 600; color: var(--kb-ink-2); }
.kb-chip-done { border-color: var(--kb-gold); background: var(--kb-gold); color: var(--kb-page); }
.kb-chip-tried { border-color: var(--kb-gold); color: var(--kb-gold); }

/* Text to study: a little larger, with a readable line length (SPEC 16.4) */
div[class*="st-key-kb_read_"] [data-testid="stMarkdownContainer"] :is(p, li) { font-size: 1.06rem; line-height: 1.65; max-width: 72ch; }
.tc-key { border-left: 4px solid var(--kb-gold); background: var(--kb-surface); padding: 0.7rem 0.95rem; border-radius: var(--kb-radius); margin: 0.25rem 0 0.9rem; font-size: 1.06rem; line-height: 1.6; max-width: 72ch; }
.tc-key b { display: block; font-size: 0.9rem; color: var(--kb-gold); margin-bottom: 2px; }
@media (min-width: 641px) { div[class*="st-key-kb_tabs_"] [role="tablist"], div[class*="st-key-kb_tabs_"] [data-baseweb="tab-list"] { flex-wrap: wrap; } }
.stApp [data-testid="stMarkdownContainer"]:has(table) { max-width: 100%; overflow-x: auto; }
.stApp .katex-display { max-width: 100%; overflow-x: auto; overflow-y: hidden; padding: 0.15rem 0; }

/* Links drawn as cards and menu rows */
div[class*="st-key-kb_card_"] { height: 100%; padding: 1rem 1.1rem 1.05rem; background: var(--kb-surface); border: 1px solid var(--kb-grid); border-radius: var(--kb-radius-l);
  position: relative; gap: 0.35rem !important; transition: border-color var(--kb-fast), background var(--kb-fast), transform var(--kb-fast); }
div[class*="st-key-kb_card_"]:hover { border-color: var(--kb-gold); background: var(--kb-raised); transform: translateY(-2px); }
div[class*="st-key-kb_card_"] h3 { padding-top: 0; }
div[class*="st-key-kb_card_"] [data-testid="stPageLink-NavLink"] { background: transparent; padding: 0; min-height: 44px; }
div[class*="st-key-kb_card_"] [data-testid="stPageLink-NavLink"]::after { content: ""; position: absolute; inset: 0; } /* the whole card is the link */
div[class*="st-key-kb_card_"] [data-testid="stPageLink"], div[class*="st-key-kb_card_"] [data-testid="stPageLink"] > div { position: static; }
div[class*="st-key-kb_card_"] [data-testid="stPageLink-NavLink"] p { color: var(--kb-gold); font-weight: 600; }
div[class*="st-key-kb_card_"] .tc-gloss { z-index: 2; }
.st-key-kb_menu { gap: 0 !important; }
.st-key-kb_menu [data-testid="stMarkdownContainer"] { margin-bottom: 0; }
[data-testid="stColumn"]:has(.st-key-kb_menu) h1, [data-testid="stColumn"]:has(div[class*="st-key-kb_level_card_"]) h1 { font-size: 1.45rem; }
.st-key-kb_menu [data-testid="stPageLink"], .st-key-kb_menu [data-testid="stPageLink-NavLink"] { width: 100%; }
.st-key-kb_menu [data-testid="stPageLink-NavLink"] { min-height: 44px; padding: 0 0.8rem; border-left: 3px solid transparent; border-radius: 0 var(--kb-radius) var(--kb-radius) 0; background: transparent;
  transition: background var(--kb-fast), border-color var(--kb-fast), padding var(--kb-fast); }
.st-key-kb_menu [data-testid="stPageLink-NavLink"]:hover { background: var(--kb-raised); border-left-color: var(--kb-gold); padding-left: 1.05rem; }
.st-key-kb_menu [data-testid="stPageLink-NavLink"] p { font-weight: 600; font-size: 1.04rem; color: var(--kb-ink); }
.kb-group { font-weight: 600; font-size: 0.95rem; color: var(--kb-gold); margin: 0.35rem 0 0; padding-top: 0.45rem; border-top: 1px solid var(--kb-grid); }

.st-key-kb_doors [data-testid="stPageLink-NavLink"] { min-height: 48px; padding: 0 1.2rem; background: var(--kb-cardinal); border-radius: var(--kb-radius); transition: background var(--kb-fast); }
.st-key-kb_doors [data-testid="stPageLink-NavLink"]:hover { background: var(--kb-cardinal-bright); }
.st-key-kb_doors [data-testid="stPageLink-NavLink"] p { color: #fff; font-weight: 600; }
div[class*="st-key-kb_level_card_"] { padding: 0.9rem 1rem 1rem; background: var(--kb-surface); border: 1px solid var(--kb-grid); border-left: 3px solid var(--kb-gold); border-radius: var(--kb-radius); gap: 0.7rem !important; }
div[class*="st-key-kb_level_card_"] h3 { padding: 0; }

/* Brand pieces */
.kb-logo { display: block; width: min(168px, 60%); height: auto; margin: 0 0 0.4rem; }
.kb-footer { margin-top: 2.2rem; padding: 1.1rem 0 0.4rem; color: var(--kb-ink-2); font-size: 0.95rem;
  background: CONTRAIL left top / min(420px, 80%) 8px no-repeat; }
.kb-splash { position: fixed; inset: 0; z-index: 999999; display: grid; place-items: center; background: var(--kb-page); pointer-events: none;
  animation: kb-out 0.45s 1.15s forwards ease-in; }
.kb-splash img { width: min(440px, 72vw); animation: kb-rise 0.7s var(--kb-ease); }
.kb-splash i { position: absolute; left: 0; right: 0; top: calc(50% + min(230px, 38vw)); height: 12px; background: CONTRAIL left / 100% 100% no-repeat;
  transform-origin: left; animation: kb-sweep 1.1s var(--kb-ease) both; }
@keyframes kb-out { to { opacity: 0; visibility: hidden; } }
@keyframes kb-rise { from { opacity: 0; transform: translate(-26px, 14px); } to { opacity: 1; transform: none; } }
@keyframes kb-sweep { from { transform: scaleX(0); } to { transform: scaleX(1); } }

/* Shared pieces of the teaching pages */
.tc-status { font-weight: 700; letter-spacing: 0.06em; padding: 0.3rem 0.7rem; border-radius: var(--kb-radius); border: 1px solid var(--kb-line); display: inline-block; white-space: nowrap; }
.tc-running { color: GOOD; }
.tc-stopped { color: var(--kb-ink-2); }
.tc-readout { color: var(--kb-ink-2); font-size: 0.95rem; font-variant-numeric: tabular-nums; }
.tc-gloss { border-bottom: 1px dotted var(--kb-gold); cursor: help; position: relative; outline: none; }
.tc-gloss:hover::after, .tc-gloss:focus::after { content: attr(data-tip); position: absolute; left: 0; top: 1.5em; z-index: 1000;
  width: max-content; max-width: min(24rem, 80vw); white-space: normal; text-align: left; background: var(--kb-raised); color: var(--kb-ink); border: 1px solid var(--kb-line);
  border-radius: var(--kb-radius); padding: 0.45rem 0.6rem; font-size: 0.9rem; line-height: 1.35; font-weight: 400; font-style: normal; box-shadow: 0 4px 14px rgba(0, 0, 0, 0.5); }
.tc-gloss:focus { color: var(--kb-ink); }
div[class*="st-key-tcrow_"], .st-key-kb_doors { flex-direction: row !important; flex-wrap: wrap !important; gap: 0.5rem !important; }
div[class*="st-key-tcrow_"] > div, .st-key-kb_doors > div { width: auto !important; flex: 0 0 auto !important; }
"""

SMALL = """
/* Narrow screens: the bar keeps the mark, the engine and one menu button */
@media (max-width: 1180px) {
  .st-key-kb_bar .st-key-kb_wide, .st-key-kb_bar > div:has(.st-key-kb_wide), .st-key-kb_bar .st-key-kb_level, .st-key-kb_bar > div:has(.st-key-kb_level) { display: none !important; }
  .st-key-kb_bar .st-key-kb_small { display: flex !important; }
}
@media (max-width: 640px) {
  .st-key-kb_mark [data-testid="stPageLink-NavLink"] { padding: 0; width: 74px; }
  .st-key-kb_mark [data-testid="stPageLink-NavLink"] p { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .st-key-kb_engine button p { max-width: 8.5rem; }
  .st-key-kb_engine button p strong { display: none; }
  [data-testid="stMainBlockContainer"] { padding-left: 0.9rem; padding-right: 0.9rem; }
  [data-testid="stColumn"]:has([class*="st-key-kb_side"]) { position: static; max-height: none; }
  [data-testid="stColumn"]:has([class*="st-key-kb_side_first"]) { order: -1; }
}
@media (prefers-reduced-motion: reduce) {
  .stApp *, .stApp *::before, .stApp *::after { animation-duration: 1ms !important; animation-delay: 0ms !important; animation-iteration-count: 1 !important; transition-duration: 1ms !important; }
  .kb-splash { display: none; }
}
"""


def sheet(good):
    """Return the whole stylesheet. good: the "running" status color (ui/theme.py)."""
    root = ":root { " + " ".join(f"{name}: {value};" for name, value in tokens.variables().items()) + " }"
    rules = "".join([BASE, BAR, ELEMENTS, SMALL])
    for word, value in (("CONTRAIL", contrail()), ("MARK", f"url('{brand_url('mark.svg')}')"), ("GOOD", good)):
        rules = rules.replace(word, value)
    return "\n".join([tokens.font_faces(COMPONENT), root, rules])
