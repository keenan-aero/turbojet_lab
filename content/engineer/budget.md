<!--
Engineer Budget Engine (SPEC 14.7.3). Costs are an illustrative index; performance
and fuel cost come from the model and the sourced fuel price.
-->

## title
Budget Engine

## intro
Choose the technology the engine is built with and see what it buys: blade technology sets how hot the turbine may run, compressor and turbine quality set their efficiencies, and the number of compressor stages sets the pressure ratio. The engine runs at full throttle, sea-level static, 50 K below its blade limit; thrust, TSFC and fuel cost come from the cycle and the sourced fuel price.

## label
Illustrative costs: real engine and part costs are not public, so cost is a relative build cost index (cost units), not money. The temperature and efficiency steps are illustrative too, anchored to this app's defaults; the stage pressure ratio of 1.3 is an illustrative typical value. The ordering is real: hotter blades, better aerodynamics and more stages each cost more.

## category.blades
Turbine blade technology

## category.quality
Compressor and turbine quality

## category.stages
Compressor stages

## option.cast_uncooled
Cast alloy, uncooled (blade limit 1300 K)

## option.superalloy_cooled
Nickel superalloy, cooled (1500 K)

## option.single_crystal
Single-crystal superalloy, cooled (1650 K)

## option.single_crystal_tbc
Single crystal with thermal-barrier coating (1750 K)

## option.basic
Basic (eta_c 0.80, eta_t 0.84)

## option.standard
Standard (eta_c 0.85, eta_t 0.88)

## option.advanced
Advanced (eta_c 0.90, eta_t 0.92)

## option.4
4 stages (r_p 2.9)

## option.6
6 stages (r_p 4.8)

## option.8
8 stages (r_p 8.2)

## option.10
10 stages (r_p 13.8)

## chart_title
Every combination: build cost against fuel cost per hour

## chart_caption
Each dot is one combination of choices, colored by thrust; the ringed dot is yours. Cheaper engines burn more fuel per hour for less thrust; the best engines cost the most to build. The useful designs sit on the lower edge of the cloud.

## mission.title
Budget Engine mission

## mission.tagline
Meet a thrust target and a fuel-cost target within a build budget.

## mission.briefing
Build an engine that makes at least {thrust} kN and burns at most US$ {fuel_cost} of fuel per hour, for a build cost of at most {budget} cost units. Exactly one combination does it.

## mission.check
Check the design

## mission.passed
Mission complete: {F} kN, US$ {cost_h}/h, build cost {build}. Score 100.

## mission.failed
Not yet: {missing}.

## miss.thrust
thrust {F} kN is below {thrust} kN

## miss.fuel_cost
fuel cost US$ {cost_h}/h is above US$ {fuel_cost}/h

## miss.budget
build cost {build} is above the budget of {budget}

## install
Install this engine

## installed
This is the current engine

## install.name
Budget Engine design

## install.help
Makes this design the current engine: on the stand, in the test cell and on the aircraft.
