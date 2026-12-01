<!-- Engineer part page: the combustor (SPEC 15.3). -->

## summary
Combustor, stations 3 -> 4: heat addition from fuel (LHV, eta_b) at nearly constant pressure.

## notes
f follows from the combustor energy balance at the commanded T4. The combustor's entropy rise is a heat-addition effect, not an entropy generation, so s_gen is reported as None. A lower eta_b burns more fuel for the same T4, so thrust is almost unchanged while TSFC rises.

## limits
Fuel-air ratio: a warning above stoichiometric, f = {f_stoich} (fuel_air_above_stoichiometric). Turbine inlet temperature: caution within {caution} K of the blade limit {T_blade} K (turbine_near_limit), critical above it (turbine_overtemperature).
