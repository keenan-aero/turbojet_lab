<!-- Test Flight for Pilot. "ui." sections go to the 3D view as plain text. -->

## title
Test Flight

## intro
Fly the [[turbojet]] on an aircraft. The [[thrust]] and fuel flow come from the engine model at your altitude and speed, so you will feel the thinner air as you climb.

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
The engine is the same thermodynamic model as everywhere in this lab, with the air flow following the air density and the speed. The aircraft is an illustrative small jet made of typical textbook values, with simplified handling: centering the stick holds the flight path. There is no wind, and no flaps. The model is valid up to Mach 0.85, so a limiter takes power off near that speed.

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
Speed | km/h

## read.h
Altitude | m

## read.throttle
Throttle | %

## ui.label
Test Flight. Press Start, then fly with the arrow keys.

## ui.start.title
Ready for takeoff

## ui.start.text
Hold W for full throttle. At about 250 km/h, hold the up arrow to lift off (a heavier aircraft needs more speed).

## ui.start.touch
Slide the tall lever up for full throttle. At about 250 km/h, push the round pad up to lift off.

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
It touched down too fast, too steeply banked, or on rough ground. A safe landing sinks slower than 3 m/s.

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
Hard landing: you sank faster than 3 m/s

## ui.cannot
Not enough thrust for this weight: the runway is too short

## ui.flameout
Flameout: the tank is empty. The engine spools down and you are gliding.

## ui.limiter
Mach 0.85: the limit of this model. Power is held back; nothing is broken.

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

## engine.label
Engine

## engine.standard
Standard engine

## engine.budget
Budget Engine design

## engine.budget.note
Starts from the design you last set in the Budget Engine. You can change it here.

## read.T4
Turbine inlet | °C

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
Pressure ratio

## spec.r_p.value
{r_p}

## spec.T4.label
Max turbine inlet

## spec.T4.value
{T4} °C

## spec.more
Blade limit {limit} °C. Efficiencies: intake {eta_d} %, compressor {eta_c} %, combustor {eta_b} %, turbine {eta_t} %, shaft {eta_m} %, nozzle {eta_n} %. Thrust and air flow are per engine, at sea level and standing still.

## spec.hot
At full throttle this engine runs hotter than its blade limit, so the flight will warn of overtemperature.

## takeoff.ok
Takeoff check: full throttle lifts off after about {distance} m of the {runway} m runway, at {speed_kmh} km/h.

## takeoff.tight
Takeoff check: it just fits. Lift-off takes about {distance} m of the {runway} m runway, so use full throttle and do not wait to pull up.

## takeoff.long
This aircraft can't take off from this runway. The engine pushes with {share} % of the aircraft's weight, so it gains speed slowly: it needs about {distance} m to reach lift-off speed, and the runway is {runway} m long.

## takeoff.stuck
This aircraft can't take off. The engine pushes with only {share} % of the aircraft's weight. Drag and wheel friction use all of it up at {top_kmh} km/h, before the {speed_kmh} km/h the wings need.

## takeoff.no_climb
This aircraft lifts off but can't climb: in the air the thrust is smaller than the drag.

## takeoff.no_thrust
This engine makes no thrust standing still: driving the compressor takes so much energy that no push is left for the jet. The aircraft can't move.

## remedy.two
Two engines would do it.

## remedy.light
A light fuel load would do it.

## remedy.both
Two engines and a light fuel load would do it.

## remedy.none
Choose a stronger engine.

## ui.overtemperature
Overtemperature: the gas is hotter than the blade limit. Reduce throttle.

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
