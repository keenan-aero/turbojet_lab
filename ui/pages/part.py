"""Engine part pages (SPEC 15.3): one page per part, at every level.

A single page with the part in the URL (?part=compressor) so a link can be shared.
The page shows the Free Play bench's engine as a compact live map with this part
highlighted; clicking another part on the map, or one of the part buttons, opens
that part. Previous/Next follow the air's path. The depth follows the level
(ui/part_view.py), and the words come from content/<level>/parts/.
"""

import streamlit as st

from ui import controls, current_engine, levels, part_view, parts, state

level = levels.current() or levels.ENGINEER
part = parts.current()
parts.show(part)
parts.write_query(part)

bench = state.FREE_PLAY
design = current_engine.design(level)
tau = current_engine.tau()
price = controls.fuel_price() if level == levels.PILOT else None
current_engine.render_note(level, "part")
part_view.render(part, level, bench, design, bench.throttle_percent(), bench.is_running(), tau, price)
