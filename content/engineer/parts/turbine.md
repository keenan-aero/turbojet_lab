<!-- Engineer part page: the turbine (SPEC 15.3). -->

## summary
Turbine, stations 4 -> 5: adiabatic expansion that supplies exactly the compressor work (plus the shaft loss).

## notes
The work balance fixes T5; eta_t then fixes the pressure drop. A lower eta_t needs a larger pressure drop for the same work, which leaves a lower P5 for the nozzle, so V6 and thrust fall.

## limits
Turbine inlet temperature T4: caution within {caution} K of the blade limit {T_blade} K (turbine_near_limit), critical above it (turbine_overtemperature).
