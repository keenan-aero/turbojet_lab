<!-- Engineer part page: the fuel line (SPEC 15.3). -->

## summary
Fuel line: delivers m_dot_f = f m_dot_a to the combustor; it has no efficiency or losses in the model.

## notes
The fuel flow is an output, not an input: the throttle commands T4, and the combustor energy balance sets f. LHV is the only fuel property the model uses.

## limits
Fuel-air ratio: a warning above stoichiometric, f = {f_stoich} (fuel_air_above_stoichiometric).
