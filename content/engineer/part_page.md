<!--
Engineer words for the clickable engine and the part pages (SPEC 15.2 and 15.3).
engine.* sections are the drawing's tooltip and panel words: {sa} {sb} are the
station numbers, {a} {b} the values there, {turbine} {compressor} {loss} the shaft
powers [kW], {value} the fuel flow [kg/s], {name} a part's name.
-->

## explore_name
the {name}

## parts_label
Components

## focus_prompt
Click a component on the cutaway, or pick one here, for its stations and its page.

## page_title
Components

## map_caption
Click another component to jump to it. The live panel shows the inlet and outlet states during the playback.

## engine.lab
Open the Combustor Lab →

## previous
← {name}

## next
{name} →

## back
← Back to the {name}

## start
Start the engine

## stopped
Engine stopped: the steady-point analysis below uses the current settings and throttle.

## equations_title
Governing equations

## numbers_title
Steady operating point at the current throttle

## what_if_title
What-if: this component's efficiency alone

## what_if_help
Changes only this efficiency, at the current throttle and settings, and runs the full cycle again. The Free Play engine is not changed.

## ts_title
Its process on the T-s diagram

## limits_title
Operating limits

## no_efficiency
The fuel line has no efficiency in this model. The what-if varies the fuel's lower heating value instead.

## engine.temperature
T{sa} → T{sb}: {a} → {b}

## engine.pressure
P{sa} → P{sb}: {a} → {b} kPa

## engine.speed
V{sa} → V{sb}: {a} → {b} m/s

## engine.shaft
W_t = {turbine} kW, W_c = {compressor} kW, loss = {loss} kW

## engine.fuel
m_dot_f = {value} kg/s

## engine.stopped
Engine stopped: ambient conditions.

## engine.hint
Click to focus.

## engine.hint_map
Click to open this component.

## engine.explore
Explore {name} →

## engine.close
Close

## engine.fuel_tag
fuel

## engine.canvas_label
Engine cross-section. Click a component to focus it.

## engine.before
Station {s}

## engine.after
Station {s}

## engine.power_title
Power [kW]

## engine.turbine_label
W_t

## engine.compressor_label
W_c

## engine.fuel_label
m_dot_f eta_b LHV

## engine.jet_label
Jet kinetic energy

## key_idea_title
Key idea

## what_does_title
What it does

## variables_title
Variables

## meaning_title
What this means for the engine

## build_title
How it's built

## exploded.label
Exploded view

## exploded.help
The parts slide apart along the axis, like a workshop drawing; each stays clickable.

## subsystems.title
What else a real engine needs

## subsystems.intro
The cycle model covers the gas path. A real engine also needs these systems, which the model does not include:

## subsystems.bearings
**Bearings and lubrication:** ball and roller bearings carry the shafts; a pumped oil system cools and lubricates them and is watched for pressure, temperature and metal particles.

## subsystems.fuel
**Fuel pumps and nozzles:** pumps raise the fuel to injection pressure, a metering unit sets the flow, and the nozzles atomize it.

## subsystems.ignition
**Ignition:** igniter plugs in the combustor, fed by an exciter, light the engine at start and can stay on in heavy rain or icing.

## subsystems.starter
**Starter:** an air-turbine or electric starter spins the compressor until the engine can run on its own.

## subsystems.sensors
**Sensors:** temperatures, pressures, shaft speeds and vibration are measured continuously.

## subsystems.fadec
**Engine control (FADEC):** a full-authority digital engine control computer turns the pilot's throttle into a fuel flow while keeping every limit (such as T4) respected.
