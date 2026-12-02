<!--
Engineer Failure Simulator (SPEC 14.7.4). {placeholders} come from the model:
before and after the failure, at the simulator's operating point.
-->

## title
Failure Simulator

## intro
Start the engine, then inject a failure and watch the live graphs and warnings respond. Each failure changes the engine the way the real failure would, and the cycle shows the consequences; afterwards the panel explains what happened, with the numbers.

## pick
Failure to inject

## inject
Inject failure

## repair
Repair and reset

## need_running
Start the engine first: failures are injected into a running engine.

## injected
Injected: {name}. Repair the engine to try another one.

## failure.bird_strike
Bird strike (damaged compressor)

## failure.overtemperature
Fuel-control fault (overtemperature)

## failure.flameout
Flameout

## failure.fuel_starvation
Fuel starvation

## happened.title
What happened

## happened.bird_strike
A bird damaged the compressor blades: its isentropic efficiency fell from {eta_c} to {eta_c_hit}. For the same pressure ratio the compressor now heats the air more (T3 {T3_before} -> {T3_after} K), so it needs more work (w_c {wc_before} -> {wc_after} kJ/kg). The turbine must supply it, which leaves less energy for the nozzle: thrust {F_before} -> {F_after} kN, TSFC {tsfc_before} -> {tsfc_after} g/(kN s). Real engines show this as higher exhaust temperature and fuel flow for the same thrust.

## happened.overtemperature
A fuel-control fault drove T4 to {T4_after} K, {over} K above the {limit} K blade limit. Thrust rose ({F_before} -> {F_after} kN), but by the creep rule of thumb (life halves every {halving} K) the turbine blades now use their life about {rate} times as fast as at the limit. A real engine control (FADEC) limits fuel to prevent this.

## happened.flameout
The flame went out (a lean blowout). With no heat added, T4 would fall toward T3 ({T3_before} K); the turbine can no longer drive the compressor, so the engine winds down and the steady model has no operating point: thrust {F_before} kN -> 0. The Combustor Lab shows how a primary zone that is too lean loses efficiency and blows out. Pilots relight with the igniters (press START).

## happened.fuel_starvation
The fuel ran out: fuel flow {fuel_before} kg/s -> 0. With no fuel there is no flame, so the engine winds down exactly as in a flameout: thrust {F_before} kN -> 0. Real aircraft prevent this with fuel gauges, low-fuel warnings and reserves.

## stall_note
Compressor stall and surge cannot be injected: the cycle model has no compressor map, so it cannot predict them (see Failure Modes).

## before
Before

## after
After
