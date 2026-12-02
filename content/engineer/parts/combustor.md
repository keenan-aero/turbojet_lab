<!-- Engineer part page: the combustor (SPEC 15.3). -->

## summary
Combustor, stations 3 -> 4: heat addition from fuel (LHV, eta_b) at nearly constant pressure.

## notes
f follows from the combustor energy balance at the commanded T4. The combustor's entropy rise is a heat-addition effect, not an entropy generation, so s_gen is reported as None. A lower eta_b burns more fuel for the same T4, so thrust is almost unchanged while TSFC rises.

## limits
Fuel-air ratio: a warning above stoichiometric, f = {f_stoich} (fuel_air_above_stoichiometric). Turbine inlet temperature: caution within {caution} K of the blade limit {T_blade} K (turbine_near_limit), critical above it (turbine_overtemperature).

## key_idea
The combustor sets T4, the cycle's energy input; any pressure it loses is pressure the nozzle never gets.

## meaning
Burning f = {f} kg of fuel per kg of air raises the gas to T4 = {T4} and adds q_in = {q_in} kJ per kg of air. T4 is the engine's real throttle: more fuel gives hotter gas and more energy for the turbine and nozzle, up to the turbine blade limit. Any pressure lost here (P4 = {P4} kPa against P3 = {P3} kPa) is pressure the turbine and nozzle cannot expand through, so it costs thrust directly. The Combustor Lab above shows what happens inside.
