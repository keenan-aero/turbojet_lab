<!-- Engineer part page: the nozzle (SPEC 15.3). -->

## summary
Nozzle, stations 5 -> 6: expansion to ambient pressure (ideally expanded), with isentropic efficiency eta_n.

## notes
P6 = P0, so there is no pressure thrust and F = m_dot_a[(1 + f)V6 - V0]. A lower eta_n leaves T6 higher and V6 lower for the same pressure ratio, so thrust falls and TSFC rises.

## limits
The nozzle pressure ratio must exceed 1: if P5 <= P0 there is no expansion, V6 = 0 (no_nozzle_pressure_ratio).
