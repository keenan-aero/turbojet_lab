<!-- Engineer part page: the fuel line (SPEC 15.3). -->

## summary
Fuel line: delivers m_dot_f = f m_dot_a to the combustor; it has no efficiency or losses in the model.

## notes
The fuel flow is an output, not an input: the throttle commands T4, and the combustor energy balance sets f. LHV is the only fuel property the model uses.

## limits
Fuel-air ratio: a warning above stoichiometric, f = {f_stoich} (fuel_air_above_stoichiometric).

## key_idea
TSFC = m_dot_f/F is the cost of thrust; in a static test it equals V6/(2 eta_th LHV).

## meaning
The fuel line delivers m_dot_f = {m_dot_f} kg/s, which releases Q_in = {Q_in} kW of heat. TSFC = {TSFC} kg/(N s) is the fuel burned per newton of thrust each second: the engine's operating-cost number. It depends on how efficiently the cycle turns that heat into jet kinetic energy (the thermal efficiency) and on how fast the jet is.

## build
Fuel flows from the tank through pumps, filters and a metering unit that the engine control computer (FADEC) commands; on the way, it also cools the engine oil in a fuel-oil heat exchanger. The nozzles at the end atomize it into the combustor.
