<!--
Pilot Failure Modes page (SPEC 14.7.4): real names and units, plain explanations.
-->

## title
Failure Modes

## intro
Jet engines are very reliable, partly because engineers study every way they can fail. Here are the main ones: what happens, why, how you would notice, and how real engines are protected.

## simulator
Try it in the Failure Simulator

## lab
See the combustor's flame go out

## what
What happens

## causes
Why it happens

## signature
How you would notice

## prevention
How engines are protected

## app
In this app

## mode.overtemperature.title
Turbine overheating

## mode.overtemperature.what
The hot gas reaching the turbine is hotter than its blades are built for. The blades slowly stretch under the load and wear out much sooner.

## mode.overtemperature.causes
Too much fuel for the amount of air, for example from a faulty fuel control, or pushing for full thrust on a very hot day.

## mode.overtemperature.signature
The turbine inlet temperature goes above its limit ({limit} K here). Blade life wears out fast: about every 15 degrees hotter halves it.

## mode.overtemperature.prevention
Special metals, heat-shield coatings and cooling air inside the blades, plus an engine computer that limits the fuel.

## mode.overtemperature.app
The overheating warning, the blade-life meter on Fly the Engine, and the Failure Simulator.

## mode.flameout.title
Flameout

## mode.flameout.what
The flame inside the combustor goes out, and the engine slows down.

## mode.flameout.causes
Too little fuel for the air: a sudden fuel cut, heavy rain or ice entering the engine, or very thin air up high.

## mode.flameout.signature
Turbine inlet temperature and thrust drop away; the engine winds down.

## mode.flameout.prevention
Careful fuel control, igniters that can be left on in heavy rain, and restarting the engine in flight.

## mode.flameout.app
The Failure Simulator.

## mode.stall.title
Compressor stall and surge

## mode.stall.what
The air stops flowing smoothly over the compressor blades. In a surge the flow breaks down with a loud bang.

## mode.stall.causes
Changing the throttle too fast, disturbed air at the inlet, or damaged blades.

## mode.stall.signature
Sudden loss of thrust, bangs, vibration and a hotter exhaust.

## mode.stall.prevention
Valves that let some air out, adjustable vanes in the compressor, and limits on how fast the fuel can change.

## mode.stall.app
Explained only: this app's engine model cannot predict stall.

## mode.fuel_starvation.title
Running out of fuel

## mode.fuel_starvation.what
No fuel reaches the engine, so the flame goes out.

## mode.fuel_starvation.causes
Empty tanks, a blocked filter or a failed pump.

## mode.fuel_starvation.signature
Fuel flow drops to zero, then the engine winds down like a flameout.

## mode.fuel_starvation.prevention
Fuel gauges and warnings, fuel reserves in every flight plan, and spare pumps.

## mode.fuel_starvation.app
The Failure Simulator.

## mode.bird_strike.title
Bird strike

## mode.bird_strike.what
A bird or other object is sucked in and damages the compressor blades.

## mode.bird_strike.causes
Birds near airports, or debris on the runway.

## mode.bird_strike.signature
The damaged compressor heats the air more for the same squeeze, so the engine gives less thrust for its fuel: here thrust falls from {F_before} to {F_after} kN at full throttle.

## mode.bird_strike.prevention
Engines are tested by firing birds into them; airports keep birds away; damaged blades are found and replaced.

## mode.bird_strike.app
The Failure Simulator and "What Went Wrong?".

## mode.bearings.title
Bearing or oil failure

## mode.bearings.what
The spinning shaft runs on oiled bearings. Without oil they overheat and wear out.

## mode.bearings.causes
Oil leaks, dirty oil or a failed oil pump.

## mode.bearings.signature
Low oil pressure, hot oil and vibration.

## mode.bearings.prevention
Oil gauges, sensors that catch metal bits in the oil, and regular checks.

## mode.bearings.app
Explained only: the model has no oil system.

## mode.icing.title
Icing

## mode.icing.what
Ice builds up on the front of the engine in cold, wet air.

## mode.icing.causes
Flying through clouds of supercooled water or ice crystals.

## mode.icing.signature
Less thrust, vibration, and in bad cases a stall or flameout.

## mode.icing.prevention
Warm air or heaters on the inlet, and special procedures in icing weather.

## mode.icing.app
Explained only.

## blade_meter.title
Blade-life meter

## blade_meter.caption
A rule of thumb (TU Graz Aeroengine Safety): about every {halving} degrees hotter halves the life of hot engine parts. Approximate.
