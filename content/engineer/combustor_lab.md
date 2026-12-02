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

## drawing.aria
Animated cross-section of the combustor: compressor air enters through the pre-diffuser, splits between the swirler and the annulus around the liner, and jets in through the primary, intermediate and dilution holes; fuel sprays from the injector and burns in the primary zone.

## drawing.chart_aria
Gas temperature and pressure along the combustor, from the dome to the exit to the turbine.

## drawing.realistic
Realistic look

## drawing.legend_note
Colors show gas temperature: a temperature map, not the flame's real color.

## drawing.realistic_note
Realistic look: a blue flame base, and the yellow-orange glow of hot soot when the mixture is rich. The numbers are unchanged.

## drawing.motion_note
Particle speeds are scaled to the model's volume flow through the drawn passages and to its hole-jet speed; the drawing's proportions and hole positions are illustrative. Hover anywhere for the zone-average temperature and pressure.

## drawing.status_ok
Burning steadily: every reading within limits

## drawing.no_flame
No flame: no heat released

## drawing.primary
Primary

## drawing.intermediate
Intermediate

## drawing.dilution
Dilution

## drawing.hottest
hottest

## drawing.inlet
Compressor air in (T3, P3)

## drawing.prediffuser
Combustor pre-diffuser
(not the engine inlet diffuser, 0 to 2)

## drawing.casing
Outer casing

## drawing.annulus
Annulus (air at P3)

## drawing.liner
Liner (gas inside at P4)

## drawing.swirler
Swirler

## drawing.injector
Fuel injector

## drawing.igniter
Igniter

## drawing.primary_holes
Primary holes

## drawing.intermediate_holes
Intermediate holes

## drawing.cooling
Cooling slots

## drawing.dilution_holes
Dilution holes

## drawing.ngv
To the turbine guide vanes

## drawing.recirculation
Recirculation zone (holds the flame)

## drawing.inside
Inside the liner

## drawing.zone_average
zone-average temperature

## drawing.air
air

## drawing.chart_T
T [K]

## drawing.chart_P
P [kPa]

## drawing.chart_x
Position along the liner [%] (0 = dome, 100 = exit)

## short.lab_flameout
FLAMEOUT: the flame has blown out

## short.lab_lean
NEAR LEAN BLOWOUT: the flame is unstable

## short.lab_rich
RICH PRIMARY ZONE: soot forms and burns out downstream

## short.lab_smoke
SMOKE: fuel leaves unburned

## short.turbine_overtemperature
TURBINE OVERTEMPERATURE

## short.turbine_near_limit
NEAR THE BLADE LIMIT

## short.fuel_air_above_stoichiometric
ABOVE STOICHIOMETRIC

## short.no_nozzle_pressure_ratio
NO THRUST: no nozzle pressure ratio

## short.combustor_removes_heat
T4 BELOW T3

## short.compressor_discharge_hot
HOT COMPRESSOR DISCHARGE

## short.other
CHECK THE WARNINGS BELOW

## explain.title
How a real combustor works

## zone.primary.title
Primary zone

## zone.primary
**{p} % of the air** enters here, through the swirler and the primary holes (typical: 20-40 %, Seitzman). All the fuel is sprayed in here and burns in swirling, recirculating gas that keeps the flame lit. Here the equivalence ratio is {phi_p} and the gas is near {Tp} K.

**If it is undersized** (too little air), the mixture is too rich: soot, smoke and carbon deposits form and hot spots damage the liner. With too much air, the flame is weak at low power and can blow out.

## zone.intermediate.title
Intermediate (secondary) zone

## zone.intermediate
**{i} % of the air** enters through the intermediate holes and the wall-cooling slots (typical: 40-60 % together). Carbon monoxide, hydrogen and soot from the primary zone finish burning, and the dissociated gas recombines and gives back the energy it was holding. Once this air is in, the gas is near {Ti} K.

**If it is undersized**, carbon monoxide, unburned fuel and soot leave the combustor (lower combustion efficiency, smoke), and the liner walls lose their cooling film and overheat.

## zone.dilution.title
Dilution zone

## zone.dilution
**{d} % of the air** enters as strong jets of cooler compressor air (typical: about 20 %). They mix into the hot core and bring the gas down to the temperature the turbine can take, evenly across the exit: T4 = {T4} K here.

**If it is undersized**, some parts of the exit stay hotter than others (hot streaks), which burns turbine vanes and blades even when the average T4 is acceptable.

## swirler.title
The swirler and the recirculation zone: how the flame stays lit

## swirler
The swirler spins the air entering the dome. The spinning flow and the sudden widening behind the dome make a slow region where part of the hot burned gas flows back toward the injector: the recirculation zone, drawn as a pair of counter-rotating eddies in the cross-section (Seitzman, slide 11). This returning hot gas lights the incoming fuel and air all the time, so the flame stays anchored near the front instead of being carried downstream; it also mixes the fuel and air.

## prediffuser.title
The pre-diffuser (not the engine's inlet diffuser)

## prediffuser
Air leaves the compressor fast. The combustor's pre-diffuser, a short widening passage right after the compressor, slows it down before it is split between the dome and the annuli. Pressure losses grow with the square of the speed, so slowing the air first keeps the combustor's losses small (a low pressure loss is one of the combustor's requirements, Seitzman, slide 2). It is a different part from the engine's inlet diffuser, stations 0 to 2, which slows the flight air before the compressor.

## injector.title
The fuel injector

## injector
Liquid fuel burns only after it evaporates, so the injector breaks it into a fine spray. A 10-micrometre droplet evaporates in about 0.1 ms, a 200-micrometre droplet in about 40 ms (Seitzman, slide 12), which is why fine atomization matters in a combustor where the gas stays only a few milliseconds. Most main combustors use air-blast atomizers, which use the air's shear to break up the fuel (slide 13). In the drawing, the spray density follows the fuel flow.

## pattern.title
Dilution holes and the pattern factor

## pattern
The dilution jets are sized to reach the middle of the liner and mix out the hot core. How even the exit becomes is measured by the pattern factor, (T_max - T4)/(T4 - T3): zero would be a perfectly even exit. The first turbine vanes see T_max, not the average, so real combustors are designed and tested to keep the pattern factor low (Seitzman, slide 2). This lab's one-dimensional zone model treats the exit as fully mixed, so it explains the pattern factor but does not compute one.

## turbine.title
Why the turbine never sees the peak flame temperature

## turbine
The hottest gas here is about {Tpk} K, far above what turbine materials can survive (this engine's blade limit is {blade} K). Only the primary zone's {p} % of the air takes part in that flame; the rest arrives downstream, so the gas reaching the turbine is the mixed-out T4 = {T4} K. The combustor first releases all of the fuel's energy, then delivers it at a temperature the turbine can take.

## misconceptions.title
Common misconceptions

## misconceptions
- **"All the air goes through the flame."** No: only the primary zone's share ({p} % here) does. The rest finishes the burning, cools the liner and dilutes the gas.
- **"Combustion is a series of explosions."** No: a jet engine burns continuously and steadily, like a blowtorch, not in separate strokes like a car engine.
- **"The flame fills the combustor."** No: it sits in the primary zone, held there by the recirculation. Most of the liner is for finishing the burn, mixing and cooling.
- **"The combustor's job is just to make the gas hot."** It must burn the fuel completely, stay lit from idle to full power and at altitude, lose little pressure, and deliver an even exit temperature the turbine can survive.

## no_flame
no flame
