<!--
Engineer words for the Combustor Lab on the combustor part page (SPEC 16.2).
{placeholders} are filled from analysis/combustor_lab.py; every number is either a
model result or a sourced value from realworld/data.py.
-->

## title
Combustor Lab

## intro
A look inside a working combustor. The cycle treats the combustor as one energy balance; the lab splits it into its zones, so you can see where the air goes, where the heat is released, how hot the flame really gets, and what makes it go out. The fuel flow is the input here: T4 follows from the same energy balance the cycle uses, and the lab then runs the cycle at that T4, so every engine number below is the model's.

## loss_note
**Pressure loss:** the lab starts at {lab_loss} % of P3, the typical loss of an annular combustor (Seitzman, Georgia Tech AE 4451). Free Play uses {bench_loss} %, the ideal cycle's constant-pressure combustor. At 0 % nothing would push air through the liner holes, so after "Load the Free Play operating point" the lab burns the same fuel at the same T4 but shows a lower P4 and a little less thrust than Free Play.

## load
Load the Free Play operating point

## reset
Reset to typical values

## fuel
Fuel flow [kg/s]

## fuel_help
The lab's input. T4 = (f eta_b LHV + cp_c T3)/((1 + f) cp_h), the cycle's own combustor balance solved for T4.

## air
Air flow [kg/s]

## altitude
Altitude [m]

## primary
Primary zone air (swirler and primary holes) [%]

## primary_help
Typical: {low}-{high} % (Seitzman, Georgia Tech AE 4451, slide 4).

## intermediate
Intermediate and wall-cooling air [%]

## intermediate_help
Typical: {low}-{high} % (Seitzman, slide 4). The dilution holes take the rest.

## dilution
Dilution air (the rest)

## loss
Combustor pressure loss, dP/P3 [%]

## loss_help
Typical: {low}-{high} % (annular to can combustors, Seitzman, slide 10). The whole loss is taken across the liner wall in the lab.

## lean
Go lean until blowout

## rich
Go rich

## profile_title
Temperature and pressure along the combustor

## profile_caption
Zone-average gas temperatures. The primary and intermediate values are equilibrium flame temperatures of the mixture admitted so far (NASA data, so dissociation is included). The gas leaving the dilution zone is exactly the cycle's T4.

## metrics_title
Zone readings

## delta_note
**Why the exit needs a small correction:** a full equilibrium calculation puts this fully mixed gas at {T_eq} K, but the cycle's T4 is {T4} K, a gap of {delta} K. The cycle's constant cp ({cp} kJ/(kg K)) makes hot gas look {direction} to heat than real combustion products, so the cycle reaches its T4 with {fuel_word} fuel than a real combustor would. The lab blends its downstream temperatures toward T4 in proportion to the air admitted, so its exit matches the cycle exactly.

## flameout_note
**Flameout.** With the primary zone at an equivalence ratio of {phi_p} (below {blowout}), the flame cannot stay lit. No heat is released, the turbine cannot drive the compressor, and the steady model has no operating point, so no engine numbers are shown. Add fuel, reduce the air flow or give the primary zone a smaller share of the air to relight it.

## approximate
Approximate: the air split, the lean limit and the pressure loss are sourced typical values (realworld/data.py); the efficiency falloff inside the lean band and the zone positions in the drawing are illustrative. The flame temperatures are chemical-equilibrium values checked against NASA TP-2359.
