<!-- Test Flight missions for Pilot (SPEC 17.8). -->

## choice.label
Mission

## free.title
Free flight

## free.tagline
No goal, no score.

## free.briefing
Fly where you like. Nothing is scored.

## climb_3000.title
Climb to 3,000 m

## climb_3000.tagline
Take off and climb to {climb} m on as little fuel as you can.

## climb_3000.briefing
**Goal:** take off and climb to {climb} m, keeping the turbine inlet below its limit. Reaching the height is worth 60 points; the other 40 compare your fuel with the best climb for this engine and load.

## thin_air.title
The thin air

## thin_air.tagline
Climb to {thin} m and watch the [[thrust]] fall.

## thin_air.briefing
**Goal:** climb to {thin} m, keeping the turbine inlet below its limit. Watch the thrust on the way up. Press T to speed up time; the score does not change.

## cruise.title
Cruise on the least fuel

## cruise.tagline
Fly {distance} km to a waypoint and burn as little fuel as possible.

## cruise.briefing
**Goal:** reach the waypoint, {distance} km away and 40 degrees to your right, on the least fuel. You start in the air at {cruise_h} m and {cruise_V} km/h. Arrive at {floor} m or higher, with at most {margin} % more fuel than the best flight. Choose your speed with care, and use T to speed up time.

## landing.title
Land on the runway

## landing.tagline
Touch down gently near the start of the runway and stop on it.

## landing.briefing
**Goal:** you are on a straight approach, 5 km from the runway. Touch down at less than {sink} m/s of sink and stop within the {runway} m. Keep the throttle low: even at idle the engine pushes a little. This mission uses one engine, because two idling engines would push too hard to slow down.

## cards.title
Test Flight missions

## cards.progress
{done} of {total} flight missions completed

## button.fly
Fly

## status.free
Not scored

## status.new
Not flown yet

## status.tried
Not passed yet

## status.passed
Completed: best score {best} / 100

## debrief.title
Debrief

## debrief.passed
Mission complete: {score} / 100

## debrief.failed
Not passed yet: {score} / 100

## debrief.why
Why it went that way

## debrief.trust
The engine numbers here are computed again with the engine model from your flight log, not taken from the browser.

## outcome.reached
You reached the goal in {minutes} minutes.

## outcome.short
The flight ended before the goal.

## outcome.crashed
The aircraft crashed before the goal.

## outcome.flameout
The tank ran dry before the goal.

## climb_3000.reached
You reached {goal} m in {minutes} minutes and burned {burned} kg of fuel.

## thin_air.reached
You reached {goal} m in {minutes} minutes and burned {burned} kg of fuel.

## cruise.reached
You reached the waypoint in {minutes} minutes and burned {burned} kg of fuel.

## cruise.short
The flight ended {left} km from the waypoint, or too low.

## landing.reached
You touched down {x_touch} m down the runway at {V_touch} km/h and stopped after another {roll} m.

## why.no_climb
You didn't get high enough to see the engine change. Hold full throttle, and pull up once you reach lift-off speed.

## why.thin
At full throttle your engine makes {F_ground} kN at sea level but only {F_top} kN at {h} m and {V} km/h, because the air is thinner. Up there it has {rho} % of its sea-level density, so the engine takes in {air_top} kg of air each second instead of {air_ground} kg. Less air means less to push out of the back.

## why.climb_good
You burned {burned} kg; the best climb we found burns {best} kg. You are as close as it gets.

## why.climb_throttle
You burned {burned} kg, {more} % more than the best climb ({best} kg), because you climbed with the throttle at {throttle} % on average. Only the thrust left over after drag lifts the aircraft, so at part throttle you fight drag for longer.

## why.climb_fast
You burned {burned} kg, {more} % more than the best climb ({best} kg), because you climbed faster than the best speed: {V_mean} km/h on average instead of about {V_best} km/h. Drag grows with the square of the speed, so less thrust was left for climbing.

## why.climb_slow
You burned {burned} kg, {more} % more than the best climb ({best} kg), because you climbed slower than the best speed: {V_mean} km/h on average instead of about {V_best} km/h. Excess thrust times speed sets the climb rate, so a slow climb takes longer and burns more.

## why.climb_path
You burned {burned} kg, {more} % more than the best climb ({best} kg). Your average speed was right; a steadier climb would close the gap.

## why.hot
The turbine inlet reached {T4} °C, above the blade limit of {limit} °C. A real blade would lose its life quickly there.

## why.cruise_good
You burned {burned} kg; the best cruise we found burns {best} kg, at about {V_best} km/h. You are as close as it gets.

## why.cruise_fast
You used {more} % more fuel than the best cruise ({best} kg) because you flew faster than the best-efficiency speed: {V_mean} km/h on average instead of about {V_best} km/h. Speed is paid for twice: in drag, which grows with the square of the speed, and in the fuel it takes to speed up.

## why.cruise_speedup
In this flight, holding your speed cost {steady} % more fuel per kilometer than holding the best speed. You also arrived at {V_end} km/h instead of about {V_best} km/h, and that extra kinetic energy took roughly {speedup} kg of fuel.

## why.cruise_slow
You used {more} % more fuel than the best cruise ({best} kg) because you flew slower than the best-efficiency speed: {V_mean} km/h on average instead of about {V_best} km/h. A slow wing needs a steep angle to carry the weight, which adds drag, and the engine runs longer.

## why.cruise_height
You used {more} % more fuel than the best cruise ({best} kg) mainly because of your height: {h_mean} m on average instead of about {h_best} m.

## why.cruise_detour
You used {more} % more fuel than the best cruise ({best} kg) because your path was {detour} % longer than the straight line. Turn to the waypoint early.

## why.cruise_uneven
You used {more} % more fuel than the best cruise ({best} kg), although your average speed and height were about right. Speeding up and slowing down costs fuel; set the throttle once and leave it.

## why.cruise_weak
This engine can't hold {cruise_h} m in level flight with this load, so there is no best cruise to compare with. Choose a stronger engine.

## why.cruise_rule
At {h} m full throttle gives {F_top} kN, against {F_ground} kN at sea level, because the air is thinner. That is why jets cruise high: the drag at a given speed falls with the air density too, so a small thrust is enough.

## why.land_good
You sank at {sink} m/s at touchdown, well inside the {sink_limit} m/s limit, at {stall_share} times the stall speed.

## why.land_hard
You sank at {sink} m/s at touchdown; the limit is {sink_limit} m/s. Raise the nose a little in the last 10 m, so the wings slow the descent.

## why.land_off
You touched down or rolled off the {runway} m runway. Aim for its start and brake as soon as the wheels are down.

## why.land_fast
You touched down at {V_touch} km/h, {stall_share} times the stall speed. The energy the brakes must remove grows with the square of the speed.

## why.land_crash
You hit the ground at {sink} m/s of sink, with too much bank, or outside the airfield.

## why.land_not_down
The flight ended before the wheels touched the runway.

## why.land_energy
At idle the engine still makes about {F_idle} kN: it has to keep turning, so some fuel always burns. With no flaps or airbrakes, that push is what makes this jet hard to slow down.

## why.land_idle
At idle the engine still makes about {F_idle} kN: it has to keep turning, so some fuel always burns. On a steep path the aircraft speeds up even with the throttle closed.

## chart.climb.x
Altitude [m]

## chart.climb.y
Full-throttle thrust [kN]

## chart.climb.caption
Full-throttle thrust along your flight, at the altitude and speed you had.

## chart.cruise.x
Speed [km/h]

## chart.cruise.y
Fuel per kilometer [kg/km]

## chart.cruise.caption
Fuel per kilometer in level flight at your average height. The lowest point is the best-efficiency speed there. The best flight can sit a little off that point: you both start at {cruise_V} km/h, and slowing down saves fuel while speeding up costs it.

## chart.you
You

## chart.best
Best flight

## table.need
Requirement

## table.you
Your flight

## table.limit
Required

## table.met
Met

## table.yes
Yes

## table.no
No

## table.score
Score

## table.points
Points

## table.of
Out of

## table.how
How

## need.height
Height reached

## need.heat
Highest turbine inlet temperature

## need.arrive
Distance to the waypoint at the end

## need.floor
Height on arrival

## need.fuel
Fuel burned

## need.runway
Touchdown point

## need.sink
Sink rate at touchdown

## need.stop
Speed at the end

## score.height
Height

## score.fuel
Fuel

## score.sink
Soft touchdown

## score.place
Touchdown point

## score.speed
Touchdown speed
