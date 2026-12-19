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
R | back to the runway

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
Back to runway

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

## ui.flameout
Flameout: the tank is empty. You are gliding.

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
