<!-- Pilot engine page. {name} placeholders are filled with computed numbers. -->

## title
Fly the Engine

## intro
Start the engine, then change the throttle and the flight conditions. The engine takes a few seconds to [[spool]] up, and the charts follow it live.

## sidebar.flight
Flight conditions

## sidebar.engine
Engine

## sidebar.cost
Fuel price

## altitude.label
Altitude [m]

## altitude.help
Height above sea level. The air gets thinner and colder as you climb.

## speed.label
Flight speed [m/s]

## speed.help
0 m/s is a test stand on the ground. Airliners cruise at about 250 m/s.

## day.label
Hot or cold day [K or °C warmer than standard]

## day.help
Positive values are a hot day, negative a cold day. A difference of 1 K is the same as 1 °C.

## r_p.label
Compressor pressure ratio (how hard the compressor squeezes)

## r_p.help
The air leaves the compressor at this many times the pressure it came in with.

## fuel_price.label
Jet fuel price [US$ per gallon]

## fuel_price.help
Default: {source}. Change it if you have a newer price.

## tab.why
Why?

## tab.cycle
The cycle in four steps

## tab.trip
Plan a trip

## quality.title
Engine quality (fixed at this level)

## quality
The parts of this engine are as good as a solid real-world design: compressor {eta_c} %, turbine {eta_t} %, nozzle {eta_n} % and intake {eta_d} % efficient, and {eta_b} % of the fuel burns completely. The Engineer level lets you change them.

## push_comparison
That is about the weight of {count} {thing}.

## engineer_view.label
See the engineer's view (T-s diagram)

## engineer_view.help
The [[T-s diagram]] plots temperature against entropy. Each part of the engine draws one line, so you can follow the gas around the cycle. The bigger the loop, the more work the cycle can do.

## metrics.thrust
The forward push of the engine.

## metrics.fuel
Fuel burned each hour, as a volume.

## metrics.cost
What that fuel costs each hour at the price in the side panel.

## metrics.co2
Carbon dioxide made each hour, about 3.16 kg for every kg of fuel.

## air_flow.label
Air flow (actual)

## air_flow.help
The mass of air going through the engine each second right now. It is less than the design value at low throttle (the engine spins slower) and in thin air up high.

## air_flow.design
Design: {air_design} kg/s at full power at sea level.

## stopped
The engine is stopped. Set the flight conditions in the side panel, then press START ENGINE.

## trip.label
Trip length at this setting [hours]

## trip.help
The fuel, cost and CO2 for a trip of this length at the current power (steady, no climb or descent).

## trip.fuel
Fuel for the trip

## trip.cost
Fuel cost for the trip

## trip.co2
CO2 for the trip

## why.thrust.title
Why? Thrust and the throttle

## why.thrust
Opening the throttle sends more fuel to the combustor, so the gas entering the turbine gets hotter (now {T4} K) and the engine spins up and swallows more air (now {air} kg/s). Hotter gas leaves the nozzle faster (now {V6} m/s). Thrust is the air flow times the speed the engine adds to it, so both effects raise the thrust.

## why.altitude.title
Why? Thin air up high

## why.altitude
At {altitude} m the air is {density} times as dense as at sea level. A jet engine swallows roughly the same volume of air each second at any height, so in thin air it takes in less mass: {air} kg/s now, against a design flow of {air_design} kg/s at full power at sea level. Less air through the engine means less thrust, so thrust falls as you climb.

## why.efficiency.title
Why? What efficiency means

## why.efficiency
The engine's thermal efficiency is {eta_th}: that share of the fuel's energy becomes extra kinetic energy of the jet. The rest leaves as hot exhaust (see the energy chart). In a test cell the engine is not moving, so none of that jet energy pushes an airplane along yet; in flight, the propulsive efficiency says how much of it does.

## why.cost.title
Why? Fuel cost

## why.cost
The engine burns {fuel} kg of fuel each second. Over an hour that is {liters} litres, and at {price} US$ per gallon it costs about US$ {cost}. Burning each kilogram of fuel also makes about 3.16 kg of CO2, because the carbon in the fuel joins with oxygen from the air.

## brayton.title
The recipe every jet engine follows (the Brayton cycle)

## brayton.intro
Every jet engine repeats the same four steps on the air that flows through it. Here they are with this engine's numbers:

## brayton.squeeze
**1. Squeeze.** The compressor raises the pressure {r_p} times, from {P2} to {P3} kPa; squeezing heats the air from {T2} to {T3} K.

## brayton.heat
**2. Heat.** Burning fuel heats the squeezed air from {T3} to {T4} K at almost constant pressure.

## brayton.expand
**3. Expand.** The hot gas expands through the turbine (which takes just enough power to drive the compressor) and then the nozzle, speeding up to {V6} m/s as its pressure falls back to the outside {P0} kPa.

## brayton.release
**4. Release.** The hot jet leaves at {T6} K and mixes with the outside air, which completes the cycle. The bigger the squeeze and the hotter the heating, the more of the fuel's energy ends up as jet speed.
