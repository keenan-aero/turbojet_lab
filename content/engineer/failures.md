<!--
Engineer Failure Modes page (SPEC 14.7.4). {placeholders} are filled from the model
at the Free Play operating point and from realworld/data.py.
-->

## title
Failure Modes

## intro
What can go wrong in a jet engine, what it looks like in the data, how real engines prevent it, and where this app shows it. The steady cycle model can show some failures directly (by changing an input the way the failure would); others it can only explain, and the page says which.

## simulator
Try it in the Failure Simulator

## lab
Try it in the Combustor Lab

## what
What it is

## causes
Causes

## signature
What it looks like in the data

## prevention
How real engines prevent it

## app
In this app

## mode.overtemperature.title
Turbine overtemperature and creep

## mode.overtemperature.what
The gas entering the turbine is hotter than the blades are designed for. Turbine blades spin under huge centrifugal load at temperatures near their material limit, so they slowly stretch (creep) until they must be replaced, or until they fail.

## mode.overtemperature.causes
Too much fuel for the air (a fuel-control fault, or demanding more thrust on a hot day or at high altitude), blocked blade cooling, or a combustor with hot streaks.

## mode.overtemperature.signature
T4 above the blade limit (here {limit} K); higher T5 and exhaust temperature. Creep life is used very fast: a rise of about 15 K halves it (TU Graz Aeroengine Safety), so the life-use rate is 2^((T4 - T_limit)/15 K). At the Free Play setting (T4 = {T4} K) the blades use life at {rate} times the rate at the limit.

## mode.overtemperature.prevention
Nickel superalloy and single-crystal blades, thermal-barrier coatings, internal cooling air, and an engine control (FADEC) that limits fuel so T4 stays below the limit; exhaust-temperature monitoring and inspections.

## mode.overtemperature.app
The critical overtemperature warning (SPEC 7), the blade-life meter on the engine pages, the Failure Simulator's fuel-control fault, and Explorer's "Don't Melt It" mission.

## mode.flameout.title
Flameout (lean blowout)

## mode.flameout.what
The flame in the combustor goes out. Without heat the turbine cannot drive the compressor, so the engine winds down.

## mode.flameout.causes
A mixture too lean to burn in the primary zone: a sudden fuel cut, a fast throttle chop, heavy rain, hail or ice entering the engine, or very thin air at high altitude.

## mode.flameout.signature
Combustion efficiency falls as the primary-zone equivalence ratio drops into the lean band (about 0.43 to 0.35 for premixed jet fuel, Seitzman); below it the flame is gone, T4 falls toward T3 and thrust collapses.

## mode.flameout.prevention
Fuel schedules that never let the primary zone get too lean, a primary zone run richer for stability, igniters that can be switched on in heavy rain, and relight procedures (the engine can be restarted in flight).

## mode.flameout.app
The Combustor Lab ("Go lean until blowout") and the Failure Simulator.

## mode.stall.title
Compressor stall and surge

## mode.stall.what
The airflow separates from the compressor blades (stall); in a surge the whole flow breaks down and can even reverse for a moment, with a loud bang and flames at the inlet or exhaust.

## mode.stall.causes
Asking a compressor for more pressure ratio than it can give at its airflow: fast throttle changes, distorted inlet air (crosswinds, high angle of attack), damaged or dirty blades.

## mode.stall.signature
Real engines show sudden drops in pressure ratio and airflow, fluctuating pressures and rising exhaust temperature.

## mode.stall.prevention
Bleed valves, variable stator vanes and multi-spool designs that keep each compressor stage near its best operating line, plus control schedules that limit how fast fuel can change.

## mode.stall.app
Explained only. The cycle model has no compressor map (it assumes any pressure ratio is reachable at any airflow), so it cannot predict stall; the app does not invent a stall flag.

## mode.fuel_starvation.title
Running out of fuel (fuel starvation)

## mode.fuel_starvation.what
No fuel reaches the combustor, so the flame goes out and the engine winds down.

## mode.fuel_starvation.causes
Empty tanks, a blocked filter, a failed fuel pump or a valve left closed.

## mode.fuel_starvation.signature
Fuel flow falls to zero, then the same signs as a flameout: T4 falls to T3 and thrust disappears.

## mode.fuel_starvation.prevention
Fuel quantity gauges and low-fuel warnings, careful flight planning with reserves, redundant pumps and cross-feed valves between tanks.

## mode.fuel_starvation.app
The Failure Simulator, and Explorer's "Fuel for the Trip".

## mode.bird_strike.title
Bird strike and foreign-object damage

## mode.bird_strike.what
A bird, stone or other object is swallowed by the inlet and damages the fan or compressor blades.

## mode.bird_strike.causes
Birds near airports, debris on runways and taxiways.

## mode.bird_strike.signature
The damaged compressor needs more work for the same pressure ratio: T3 rises, less work is left for the nozzle, so thrust falls and TSFC rises. In the Failure Simulator the compressor efficiency falls from {eta_c} to {eta_c_hit}, and at full throttle thrust falls from {F_before} to {F_after} kN.

## mode.bird_strike.prevention
Engines are certified to keep running (or to fail safely) after swallowing birds of set sizes; airports manage birds and sweep runways; damaged blades are found by inspection and replaced.

## mode.bird_strike.app
The Failure Simulator, Pilot's "What Went Wrong?" and Engineer's Engine Diagnosis missions.

## mode.bearings.title
Bearing or lubrication failure

## mode.bearings.what
The shaft runs in bearings fed by oil. If the oil stops or a bearing wears out, it overheats, vibrates and can seize.

## mode.bearings.causes
Oil leaks or contamination, a failed oil pump, wear and fatigue.

## mode.bearings.signature
Real engines show falling oil pressure, rising oil temperature, metal particles in the oil and growing vibration.

## mode.bearings.prevention
Oil pressure and temperature monitoring, magnetic chip detectors, vibration monitoring and scheduled oil analysis.

## mode.bearings.app
Explained only: the cycle model has no shaft dynamics or lubrication system (its mechanical efficiency eta_m stands in for friction losses).

## mode.icing.title
Icing

## mode.icing.what
Ice builds up on the inlet, fan or early compressor parts in cold, wet air. It disturbs the airflow and pieces breaking off can damage blades or put the flame out.

## mode.icing.causes
Flying through supercooled water droplets or ice crystals.

## mode.icing.signature
Real engines can show reduced thrust, vibration, and in severe cases stall or flameout.

## mode.icing.prevention
Hot bleed air or electric heating of the inlet lip and spinner, ice-protection procedures, and certification testing in icing conditions.

## mode.icing.app
Explained only: the model has no water, ice or inlet geometry.

## blade_meter.title
Blade-life meter

## blade_meter.caption
Approximate engineering rule of thumb: creep life halves for every {halving} K rise in temperature (TU Graz Aeroengine Safety), applied to T4 with the blade cooling unchanged. Real blade lives depend on stress, cooling and material.
