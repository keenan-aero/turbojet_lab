<!-- Engineer part page: the turbine (SPEC 15.3). -->

## summary
Turbine, stations 4 -> 5: adiabatic expansion that supplies exactly the compressor work (plus the shaft loss).

## notes
The work balance fixes T5; eta_t then fixes the pressure drop. A lower eta_t needs a larger pressure drop for the same work, which leaves a lower P5 for the nozzle, so V6 and thrust fall.

## limits
Turbine inlet temperature T4: caution within {caution} K of the blade limit {T_blade} K (turbine_near_limit), critical above it (turbine_overtemperature).

## key_idea
The compressor fixes the turbine's work; the turbine's efficiency decides how much pressure that work costs.

## meaning
The turbine takes exactly the compressor's work out of the hot gas: the temperature falls from T4 = {T4} to T5 = {T5} K (w_t = {w_t} kJ per kg of air). The pressure left at P5 = {P5} kPa is what the nozzle can turn into jet speed. A less efficient turbine needs a bigger pressure drop for the same work, so P5 falls and thrust falls even though T5 stays the same.

## build
Turbine blades are nickel superalloy, cast as single crystals (investment casting with directional solidification, so no grain boundaries weaken them at high temperature). Internal cooling passages and laser-drilled film-cooling holes keep the metal below the gas temperature, and a yttria-stabilized zirconia thermal-barrier coating insulates it (NASA). They are among the most expensive parts: in an industrial gas turbine the blades are estimated at about {blade_cost} % of the cost (Thunder Said Energy); aero-engine part costs are not public.
