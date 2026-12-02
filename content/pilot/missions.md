<!--
Pilot missions (SPEC 14.4 and 15.5): guided briefings, a hint button, and debriefs
written for a non-engineer. The scoring is the Engineer mission's (game/missions.py);
only the words change. {placeholders} are filled with the attempt's numbers.
-->

## page.title
Missions

## page.intro
Guided missions with real numbers. Each one has a briefing, hints when you want them, and a plain-language debrief.

## page.progress
Missions completed: {done} of {total}

## button.play
Start mission

## button.again
Play again

## button.back
Back to missions

## status.new
Not attempted

## status.passed
Completed: best score {best} / 100

## status.tried
Not passed yet: best score {best} / 100

## hint.button
Show a hint

## hint.more
Show another hint

## controls.title
Your controls

## controls.r_p
Compressor pressure ratio (how hard the compressor squeezes)

## controls.T4
Turbine temperature limit [K] (the hottest the gas may get at full throttle)

## controls.throttle
Throttle [%]

## submit
Score my engine

## debrief.title
How did it go?

## debrief.passed
Mission complete! Score {score} / 100.

## debrief.failed
Not passed yet. Score {score} / 100. Read why below, change your settings and try again.

## debrief.met
Met

## debrief.missed
Not met

## debrief.details
The engineer's details (scores and criteria)

## takeoff.title
Takeoff

## takeoff.tagline
Make exactly the takeoff thrust with the coolest turbine you can.

## takeoff.briefing
The airline needs **{target} kN** of thrust for takeoff, on a standard day at sea level and standing still. Hotter turbines wear out faster, so make the thrust with the **lowest turbine temperature limit** you can. You control how hard the compressor squeezes, the turbine temperature limit and the throttle.

## takeoff.hint.1
Thrust comes from heating the air and blowing it out fast. A hotter turbine limit gives more thrust, so lower it until you only just reach the target.

## takeoff.hint.2
Squeezing harder is not always better: past a certain pressure ratio, the turbine needs so much energy to drive the compressor that less is left for the jet. Try a pressure ratio around 8 to 14 and adjust the temperature limit.

## takeoff.why
Thrust grows with the turbine temperature, and each pressure ratio needs a different temperature to reach the target. The best engine finds the pressure ratio where the least heat is needed.

## hot_day.title
Hot Day

## hot_day.tagline
Make the takeoff thrust on a hot day, and keep the turbine cool.

## hot_day.briefing
Same airline, same **{target} kN**, but today is **{offset} K hotter** than standard. Hot air is thinner and harder to squeeze, so the engine needs more heat for the same thrust. Find the lowest turbine temperature limit that still makes the target.

## hot_day.hint.1
On a hot day the compressor needs more work to squeeze the same air, so you will need a hotter turbine limit than on a standard day.

## hot_day.hint.2
The best pressure ratio shifts a little on a hot day. Start near the Takeoff answer, then move the pressure ratio a step at a time and lower the temperature limit as far as it goes.

## hot_day.why
Warmer air means the compressor works harder, which leaves less energy for the jet. The engine makes up for it with a hotter turbine.

## cruise.title
Cruise

## cruise.tagline
At cruise, get the most useful work out of every kilogram of fuel.

## cruise.briefing
The aircraft cruises at **{altitude} m** and **{speed} m/s**. Set the compressor pressure ratio and the throttle for the **best overall efficiency** (useful push power divided by fuel energy), while still making at least **{minimum} kN** of thrust.

## cruise.hint.1
Overall efficiency rewards a high pressure ratio: squeezing more before burning makes better use of the fuel.

## cruise.hint.2
At cruise, a lower throttle makes a slower jet that is closer to the flight speed, which wastes less energy, as long as you keep the minimum thrust.

## cruise.why
The best cruise engine squeezes hard and runs just fast enough: a jet much faster than the plane throws energy away.

## station_detective.title
Station Detective

## station_detective.tagline
Match each temperature and pressure reading to the part the air has just left.

## station_detective.briefing
The test cell's sensors got mixed up! Each card is a reading of the air just after one part of the engine, at the current Fly the Engine settings and throttle. Drag each temperature card to a temperature spot and each pressure card to a pressure spot, then press **Check**. You can also tap a card, then tap a spot.

## station_detective.hint.1
The air heats up in the compressor and much more in the combustor; it cools in the turbine and the nozzle.

## station_detective.hint.2
The pressure jumps in the compressor, stays nearly the same in the combustor, and drops in the turbine and nozzle. On the ground, the nozzle lets it out at outside pressure.

## station_detective.check
Check

## station_detective.reset
Start over

## station_detective.tray
Readings

## station_detective.row.T
Temperature leaving

## station_detective.row.P
Pressure leaving

## station_detective.solved
Case solved! Every reading matches the live engine model.

## station_detective.partly
{right} of {total} readings are in the right place. The red ones are wrong: try again.

## station_detective.new
New readings

## station_detective.note
The readings come from the engine model at the Fly the Engine settings: change the flight conditions there and press New readings for a new case.

## what_went_wrong.title
What Went Wrong?

## what_went_wrong.tagline
Something broke inside a test engine. Read the gauges before and after, and work out what happened.

## what_went_wrong.briefing
This engine ran at full throttle, then something went wrong. The table shows the temperature and pressure at each station before and after. Which part changed first? That tells you what failed.

## what_went_wrong.thrust
Thrust before: {before} kN. Thrust after: {after} kN.

## what_went_wrong.question
What went wrong?

## what_went_wrong.check
Check my answer

## what_went_wrong.choice.bird_strike
A bird damaged the compressor

## what_went_wrong.choice.overtemperature
The fuel control sent too much fuel

## what_went_wrong.choice.turbine_damage
The turbine blades are damaged

## what_went_wrong.choice.nozzle_damage
The nozzle is damaged

## what_went_wrong.not_it
Not "{name}".

## what_went_wrong.hint.bird_strike
Hint: look at the air leaving the compressor (station 3). Is it hotter than before, for the same pressure?

## what_went_wrong.hint.overtemperature
Hint: look at the gas going into the turbine (station 4). Did it get hotter?

## what_went_wrong.hint.turbine_damage
Hint: look at the turbine's exit pressure (station 5). The temperature there did not change, but did the pressure?

## what_went_wrong.hint.nozzle_damage
Hint: everything up to the turbine exit is the same. What changed only at the very end (station 6)?

## what_went_wrong.right
Right: {name}. Score {score} / 100.

## what_went_wrong.debrief.bird_strike
A damaged compressor heats the air more for the same squeeze, so station 3 got hotter while its pressure stayed the same. It needs more power from the turbine, which leaves less for the jet, so thrust fell.

## what_went_wrong.debrief.overtemperature
Too much fuel made the gas entering the turbine (station 4) much hotter, above the blades' limit. Thrust went up, but the blades now wear out very fast; a real engine's computer prevents this.

## what_went_wrong.debrief.turbine_damage
The turbine still had to take the same power from the gas, so the temperature leaving it stayed the same, but a damaged turbine wastes more of the pressure doing it. Station 5 lost pressure, the nozzle had less to work with, and thrust fell.

## what_went_wrong.debrief.nozzle_damage
Everything up to the turbine exit was unchanged. A damaged nozzle turns less of the hot gas's energy into jet speed, so the gas left it hotter (station 6) and thrust fell.

## what_went_wrong.new
New engine

## budget.title
Budget Engine

## budget.tagline
Build an engine strong enough for the job without going over budget.
