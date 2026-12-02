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
What that fuel costs each hour at the price in the sidebar.

## metrics.co2
Carbon dioxide made each hour, about 3.16 kg for every kg of fuel.

## stopped
The engine is stopped. Set the flight conditions in the sidebar, then press START ENGINE.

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
