<!-- Test Flight for Engineer. "ui." sections go to the 3D view as plain text. -->

## title
Test Flight

## intro
Fly a [[turbojet]] on an illustrative aircraft. `run_cycle` is tabulated over power, altitude and flight speed, with the air flow scaled by the stagnation density at the compressor face, and the browser interpolates that table within 0.5 % of the cycle.

## engines.label
Engines

## engines.1
One engine

## engines.2
Two engines

## engines.help
A second engine doubles the thrust and the fuel flow.

## fuel.label
Fuel load

## fuel.light
Light ({kg} kg)

## fuel.half
Half ({kg} kg)

## fuel.full
Full ({kg} kg)

## fuel.help
A heavier aircraft needs more speed, and so more runway, to lift off.

## loading
Running the engine model over the flight range...

## limits.title
What is modeled, and what is not

## limits
**Engine.** Subsonic, no inlet shocks, fixed pressure ratio and component efficiencies at every flight condition, and no compressor map, so no engine stall or surge. A flameout gives zero thrust; windmilling drag is left out.

**Aircraft (empirical, kept apart from the cycle).** A point mass with a linear lift curve up to C_L,max, the drag polar C_D = C_D0 + k C_L^2 and a transonic drag rise. Handling is arcade: the stick asks for a load factor, and centering it holds the flight path. No wind, flaps, landing-gear drag or ground effect, and the second engine's mass is left out.

**Validity.** The table and the polar end at Mach 0.85, so a limiter takes power off near it. Equations and checks are in THEORY.md, Section 13.

The aircraft's numbers:

## keys
Up / Down arrow | nose up / nose down
Left / Right arrow | bank left / right
W / S | throttle up / down
Space or B | wheel brakes
C | cockpit or chase view
T | time speed, 1x to 8x
P | pause
R | start again

## touch
Round pad up / down | nose up / nose down
Round pad left / right | bank left / right
Tall lever | throttle
Brake | wheel brakes

## read.V
Speed | m/s

## read.h
Altitude | m

## read.throttle
Throttle | %

## ui.label
Test Flight. Press Start, then fly with the arrow keys.

## ui.start.title
Ready for takeoff

## ui.start.text
Hold W for full throttle. Rotate at about 65 to 70 m/s with the up arrow, depending on the fuel load.

## ui.start.touch
Slide the tall lever up for full throttle. Rotate at about 65 to 70 m/s by pushing the round pad up.

## ui.start.button
Start the flight

## ui.paused.title
Paused

## ui.paused.text


## ui.paused.button
Keep flying

## ui.crashed.title
The aircraft crashed

## ui.crashed.text
Sink rate over 6.1 m/s, bank over 15 degrees, or contact outside the airfield.

## ui.crashed.button
Back to the runway

## ui.pause
Pause

## ui.reset
Start again

## ui.cockpit
Cockpit view

## ui.chase
Chase view

## ui.warp
Time {n}x

## ui.flip
Invert pitch

## ui.full
Full screen

## ui.fps
{fps} fps

## ui.airborne
Airborne

## ui.landed
Landed

## ui.hard_landing
Hard landing: sink rate over 3.05 m/s (10 ft/s)

## ui.cannot
T/W too low: this runway is too short for lift-off

## ui.flameout
Flameout: the tank is empty. The engine spools down and you are gliding.

## ui.limiter
Mach 0.85: the model's validity limit. Power is held back; this is not an engine fault.

## ui.stall
Stall: lower the nose and add power

## ui.overrun
Off the runway

## ui.no_fullscreen
Full screen is not allowed here.

## ui.no_webgl
This page needs 3D graphics (WebGL), and this browser has them turned off. Try another browser.

## ui.brake
Brake

## ui.stick
Control stick

## ui.lever
Throttle lever

## read.climb
Climb | m/s

## read.heading
Heading | deg

## read.thrust
Thrust | kN

## read.fuel
Fuel | kg

## read.mach
Mach |

## engine.label
Engine

## engine.standard
Standard engine

## engine.budget
Budget Engine design

## engine.budget.note
Starts from the design you last set in the Budget Engine. You can change it here.

## read.T4
T4 | K

## read.fuel_flow
Flow | kg/s

## spec.thrust.label
Static thrust

## spec.thrust.value
{thrust} kN

## spec.air.label
Design air flow

## spec.air.value
{air} kg/s

## spec.r_p.label
Pressure ratio r_p

## spec.r_p.value
{r_p}

## spec.T4.label
Max T4

## spec.T4.value
{T4} K

## spec.more
Blade limit {limit} K. Efficiencies: eta_d {eta_d} %, eta_c {eta_c} %, eta_b {eta_b} %, eta_t {eta_t} %, eta_m {eta_m} %, eta_n {eta_n} %. Thrust and air flow are per engine, sea level static.

## spec.hot
At full throttle this engine runs hotter than its blade limit, so the flight will warn of overtemperature.

## takeoff.ok
Takeoff check (same equations as the flight): lift-off after {distance} m of the {runway} m runway at {speed} m/s; T/W = {share} %.

## takeoff.tight
Takeoff check: it just fits. Lift-off after {distance} m of the {runway} m runway at {speed} m/s; T/W = {share} %.

## takeoff.long
This aircraft can't take off from this runway: T/W is only {share} % ({thrust} kN on {weight} kN), so it accelerates slowly and needs {distance} m to reach lift-off at {speed} m/s. The runway is {runway} m long.

## takeoff.stuck
This aircraft can't take off: T/W is only {share} % ({thrust} kN on {weight} kN). Drag plus rolling friction balances the thrust at {top} m/s, below the {speed} m/s needed for lift-off.

## takeoff.no_climb
This aircraft lifts off but can't climb: in the air, thrust is smaller than drag (no excess power).

## takeoff.no_thrust
This engine makes no static thrust: after the turbine has driven the compressor, P5 is at or below P0, so there is no jet. The aircraft can't move.

## remedy.two
Two engines would do it.

## remedy.light
A light fuel load would do it.

## remedy.both
Two engines and a light fuel load would do it.

## remedy.none
Choose an engine with more thrust (more air flow, a higher T4 or better components).

## ui.overtemperature
Overtemperature: T4 is above this engine's blade limit. Reduce throttle.

## ui.low_fuel
Low fuel: less than 5 minutes left at this fuel flow

## ui.diagram
T-s diagram

## ui.diagram_T
T

## ui.diagram_s
s

## ui.diagram_out
Engine out

## engine.saved
Saved Comparison case

## engine.saved.missing
To fly a saved Comparison Lab case, save an operating point in Free Play first.

## engine.note
Design values and spool time constant of the current engine, as set in Free Play. The flight replaces its altitude, speed, hot-day offset, throttle and density option.

## engine.saved.note
The case's design values. The flight replaces its altitude, speed, hot-day offset, throttle and density option.

## saved.label
Saved case

## read.T3
T3 | K

## read.tsfc
TSFC | g/(kN s)

## ui.end
End flight

## ui.goal_height
{left} m to go

## ui.goal_waypoint
Waypoint {km} km

## ui.goal_left
turn left {deg}°

## ui.goal_right
turn right {deg}°

## ui.goal_land
Runway {km} km ahead

## ui.goal_down
Brake and stop

## ui.reached.title
Goal reached

## ui.ended.title
Flight ended

## ui.reached.text
Your debrief is below this view.

## ui.ended.text
Your debrief is below this view.

## ui.reached.button
Fly it again

## ui.ended.button
Fly it again

## engine.install
Install this engine

## engine.installed
This is the current engine.

## engine.flying
Flying now: {name}
