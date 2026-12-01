"""The Explorer guide character (SPEC 14.3 and 15.6).

An original design: Breezy, a round puff of air with wind streaks, who introduces
each part page and mission in one or two sentences. Drawn as inline SVG (no image
files); the name and the alt text come from content/explorer/guide.md.
"""

import html

import streamlit as st

from ui import content, theme

# Inline SVG, 96 x 80: three overlapping circles make the puff; wind streaks behind it.
SVG = """<svg class="tc-guide-art" viewBox="0 0 96 80" width="84" height="70" role="img" aria-label="{alt}">
<g stroke="#9fc4ec" stroke-width="3" stroke-linecap="round" fill="none" opacity="0.8">
<path d="M4 30 H22"/><path d="M2 42 H18"/><path d="M6 54 H22"/></g>
<g fill="#cfe5fb" stroke="#7fb2e5" stroke-width="2">
<circle cx="42" cy="44" r="18"/><circle cx="62" cy="34" r="20"/><circle cx="74" cy="50" r="16"/></g>
<ellipse cx="57" cy="47" rx="26" ry="14" fill="#cfe5fb"/>
<ellipse cx="56" cy="27" rx="7" ry="4" fill="#ffffff" opacity="0.8"/>
<circle cx="52" cy="42" r="3.6" fill="#1d2433"/><circle cx="68" cy="42" r="3.6" fill="#1d2433"/>
<circle cx="53.2" cy="40.8" r="1.2" fill="#ffffff"/><circle cx="69.2" cy="40.8" r="1.2" fill="#ffffff"/>
<path d="M53 51 Q60 58 67 51" stroke="#1d2433" stroke-width="2.4" fill="none" stroke-linecap="round"/>
<circle cx="46" cy="50" r="3" fill="#f4a3a3" opacity="0.6"/><circle cx="74" cy="50" r="3" fill="#f4a3a3" opacity="0.6"/>
</svg>"""

CSS = """<style>
.tc-guide { display: flex; align-items: center; gap: 12px; margin: 4px 0 12px; }
.tc-guide-art { flex: 0 0 auto; animation: tc-guide-bob 3s ease-in-out infinite; }
.tc-guide-bubble { position: relative; background: %(surface)s; border: 1px solid %(axis)s; border-radius: 14px;
  padding: 10px 14px; font-size: 1.1rem; line-height: 1.5; color: %(ink)s; }
.tc-guide-bubble b { color: %(ink)s; }
@keyframes tc-guide-bob { 0%%, 100%% { transform: translateY(0); } 50%% { transform: translateY(-5px); } }
@media (prefers-reduced-motion: reduce) { .tc-guide-art { animation: none; } }
</style>"""


def guide_html(text):
    """Return the guide with a speech bubble saying `text` (Markdown-free plain text or safe HTML)."""
    words = content.sections("guide", "explorer")
    art = SVG.format(alt=html.escape(words["alt"], quote=True))
    css = CSS % {"surface": theme.SURFACE_RAISED, "axis": theme.AXIS, "ink": theme.INK_PRIMARY}
    bubble = f'<div class="tc-guide-bubble"><b>{html.escape(words["name"])}:</b> {text}</div>'
    return f'{css}<div class="tc-guide">{art}{bubble}</div>'


def say(text):
    """Draw the guide saying `text` (already rendered with ui.content.render)."""
    st.markdown(guide_html(text), unsafe_allow_html=True)
