<!--
Engineer Timed Failure Diagnosis (SPEC 14.8): Engine Diagnosis against the clock.
-->

## title
Timed Failure Diagnosis

## tagline
A test engine has one damaged component. Find it from the station data before the clock runs down.

## briefing
One component of this test engine (flight speed 200 m/s) is degraded: a diffuser, compressor, turbine or nozzle efficiency, or a combustor pressure loss. Work out each device's efficiency from its inlet, exit and ideal states and find the one that is off. Points per guess are 100, 70, 45, 25, then 10; they keep full value for 60 s, then fall linearly to half at 180 s. A score of 50 passes.

## clock_help
Seconds since this engine was drawn. The clock stops at the right answer; the page shows it when you interact.

## question
Which component is degraded?

## submit
Submit diagnosis

## passed
Found in {seconds} s on guess {guesses}: time factor {factor}, score {score} / 100. Passed.

## slow
Found in {seconds} s on guess {guesses}: time factor {factor}, score {score} / 100. Below 50: try a new engine.

## new
New test engine
