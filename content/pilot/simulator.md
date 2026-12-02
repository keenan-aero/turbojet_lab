<!--
Pilot Failure Simulator (SPEC 14.7.4): plain explanations with the model's numbers.
-->

## title
Failure Simulator

## intro
Start the engine, pick a problem and inject it. Watch the engine, the charts and the warnings change, then read what happened.

## pick
Problem to inject

## inject
Inject the problem

## repair
Fix the engine

## need_running
Start the engine first.

## injected
Injected: {name}. Fix the engine to try another one.

## failure.bird_strike
Bird strike

## failure.overtemperature
Faulty fuel control (overheating)

## failure.flameout
Flameout

## failure.fuel_starvation
Out of fuel

## happened.title
What happened

## happened.bird_strike
A bird damaged the compressor blades, so the compressor works less well. It now heats the air more for the same squeeze (air leaving it: {T3_before} -> {T3_after} K) and takes more power from the turbine. Less is left to push the jet out: thrust {F_before} -> {F_after} kN, and more fuel is burned for each unit of thrust.

## happened.overtemperature
The fuel control failed and sent too much fuel. The gas entering the turbine reached {T4_after} K, {over} K over its {limit} K limit. Thrust went up ({F_before} -> {F_after} kN), but the blades now wear out about {rate} times faster than at their limit. Real engines have a computer that stops this.

## happened.flameout
The flame went out. Without heat, the turbine cannot keep the compressor turning, so the engine winds down and the thrust drops from {F_before} kN to zero. Pilots can relight it (press START).

## happened.fuel_starvation
The fuel ran out ({fuel_before} kg/s -> 0). No fuel means no flame, so the engine winds down and the thrust drops from {F_before} kN to zero.

## stall_note
A compressor stall cannot be shown here: this engine model cannot predict it (see Failure Modes).

## before
Before

## after
After
