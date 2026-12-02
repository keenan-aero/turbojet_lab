<!-- Engineer part page: the nozzle (SPEC 15.3). -->

## summary
Nozzle, stations 5 -> 6: expansion to ambient pressure (ideally expanded), with isentropic efficiency eta_n.

## notes
P6 = P0, so there is no pressure thrust and F = m_dot_a[(1 + f)V6 - V0]. A lower eta_n leaves T6 higher and V6 lower for the same pressure ratio, so thrust falls and TSFC rises.

## limits
The nozzle pressure ratio must exceed 1: if P5 <= P0 there is no expansion, V6 = 0 (no_nozzle_pressure_ratio).

## key_idea
Everything upstream ends up as jet speed: F = m_dot_a[(1 + f) V6 - V0].

## meaning
The nozzle expands the gas from P5 = {P5} kPa to ambient pressure, turning its enthalpy drop (T5 = {T5} K to T6 = {T6} K) into a jet speed of V6 = {V6} m/s. Thrust is the air flow times the speed it gains, so everything upstream (pressure ratio, T4, the component efficiencies) ends up here as V6. A less efficient nozzle leaves the gas hotter and slower.

## build
The nozzle and exhaust duct are nickel-alloy or titanium sheet structures, welded and formed to keep their shape while hot. Engines with afterburners use variable nozzles with movable flaps.
