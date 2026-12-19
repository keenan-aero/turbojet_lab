<!-- Test Flight missions for Engineer (SPEC 17.8). -->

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
**Goal:** take off and climb to {climb} m with T4 within the blade limit. 60 points for the height, 40 for fuel burned against the best constant-speed climb a scripted pilot finds with this engine and load.

## thin_air.title
The thin air

## thin_air.tagline
Climb to {thin} m and watch the [[thrust]] fall.

## thin_air.briefing
**Goal:** climb to {thin} m with T4 within the blade limit, and watch the thrust follow the air density. Scored like the 3,000 m climb. Time speed-up (T) runs more fixed steps per frame, so it changes nothing in the result.

## cruise.title
Cruise on the least fuel

## cruise.tagline
Fly {distance} km to a waypoint and burn as little fuel as possible.

## cruise.briefing
**Goal:** reach the waypoint, {distance} km away at 40 degrees right, on the least fuel. You start at {cruise_h} m and {cruise_V} m/s. Arrive at {floor} m or higher (a glide is not a saving) with at most {margin} % more fuel than the best flight of the reference model.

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
The browser sends a 1 Hz flight log; Python judges the goal from it and recomputes every engine number with run_cycle.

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
Touchdown {x_touch} m down the runway at {V_touch} m/s; ground roll {roll} m.

## why.no_climb
You didn't get high enough to see the engine change. Hold full throttle, and pull up once you reach lift-off speed.

## why.thin
At full throttle your engine makes {F_ground} kN at sea level but only {F_top} kN at {h} m and {V} m/s ({F_share} %), because the air is thinner: rho is {rho} % of its sea-level value, so the air flow falls from {air_ground} to {air_top} kg/s. The specific thrust goes from {spec_ground} to {spec_top} N per kg/s: colder air raises the jet speed for the same T4, while the flight speed takes ram drag off it. The air flow is what decides.

## why.climb_good
You burned {burned} kg; the best climb we found burns {best} kg. You are as close as it gets.

## why.climb_throttle
You burned {burned} kg, {more} % more than the best climb ({best} kg), because the mean throttle was {throttle} %. The climb rate is (T - D)V/W: drag takes its share first, so cutting T by a little cuts the excess by a lot and the climb takes longer.

## why.climb_fast
You burned {burned} kg, {more} % more than the best climb ({best} kg), because you climbed faster than the best speed: {V_mean} m/s on average against about {V_best} m/s. Parasite drag grows with V^2, so the excess power (T - D)V fell.

## why.climb_slow
You burned {burned} kg, {more} % more than the best climb ({best} kg), because you climbed slower than the best speed: {V_mean} m/s on average against about {V_best} m/s. The climb rate is (T - D)V/W, so a low V gives a low climb rate and a longer burn.

## why.climb_path
You burned {burned} kg, {more} % more than the best climb ({best} kg). Your average speed was right; a steadier climb would close the gap.

## why.hot
T4 reached {T4} K, above the {limit} K blade limit.

## why.cruise_good
You burned {burned} kg; the best cruise the reference finds burns {best} kg, at about {V_best} m/s and {h_best} m. You are as close as it gets.

## why.cruise_fast
You used {more} % more fuel than the best cruise ({best} kg) because you flew faster than the best-efficiency speed: {V_mean} m/s on average instead of about {V_best} m/s. Speed is paid for twice: in drag, which grows with V^2, and in the fuel it takes to speed up. Fuel per distance is TSFC*D/V.

## why.cruise_speedup
In this flight, holding your speed cost {steady} % more fuel per kilometer than holding the best speed. You also arrived at {V_end} m/s instead of about {V_best} m/s, and that extra kinetic energy took roughly {speedup} kg of fuel.

## why.cruise_slow
You used {more} % more fuel than the best cruise ({best} kg) because you flew slower than the best-efficiency speed: {V_mean} m/s on average against about {V_best} m/s. Fuel per distance is TSFC*D/V; at low V the induced drag k*C_L^2 grows and the trip takes longer.

## why.cruise_height
You used {more} % more fuel than the best cruise ({best} kg) mainly because of your height: {h_mean} m on average instead of about {h_best} m.

## why.cruise_detour
You used {more} % more fuel than the best cruise ({best} kg) because your path was {detour} % longer than the straight line. Turn to the waypoint early.

## why.cruise_uneven
You used {more} % more fuel than the best cruise ({best} kg), although your average speed and height were about right. Speeding up and slowing down costs fuel; set the throttle once and leave it.

## why.cruise_weak
Full thrust is below the level-flight drag at the cruise height with this load, so the reference finds no cruise to compare with.

## why.cruise_rule
At {h} m full throttle gives {F_top} kN, against {F_ground} kN at sea level, because rho is {rho} % of its sea-level value. Drag at a given speed falls with rho as well, which is why a jet cruises high; the colder air also lowers TSFC at a fixed T4.

## why.land_good
You sank at {sink} m/s at touchdown, well inside the {sink_limit} m/s limit, at {stall_share} times the stall speed.

## why.land_hard
You sank at {sink} m/s at touchdown; the limit is {sink_limit} m/s. Raise the nose a little in the last 10 m, so the wings slow the descent.

## why.land_off
You touched down or rolled off the {runway} m runway. Aim for its start and brake as soon as the wheels are down.

## why.land_fast
You touched down at {V_touch} m/s, {stall_share} times the stall speed. The kinetic energy the brakes must remove grows with V^2.

## why.land_crash
You hit the ground at {sink} m/s of sink, with too much bank, or outside the airfield.

## why.land_not_down
The flight ended before the wheels touched the runway.

## why.land_energy
At idle (T4 = 700 K) the engine still makes about {F_idle} kN at your touchdown speed. With no flaps or airbrakes in the model, that idle thrust is what makes the jet hard to slow down.

## why.land_idle
At idle (T4 = 700 K) the engine still makes about {F_idle} kN. On a path steeper than (D - T_idle)/W the aircraft speeds up with the throttle closed.

## chart.climb.x
Altitude [m]

## chart.climb.y
Full-throttle thrust [kN]

## chart.climb.caption
run_cycle at full throttle, at the altitude and speed you had along the flight.

## chart.cruise.x
Speed [m/s]

## chart.cruise.y
Fuel per kilometer [kg/km]

## chart.cruise.caption
Level-flight fuel per kilometer at your average height, from the engine table and the drag polar. The minimum is the best-range speed there. The best flight can sit a little off that point: you both start at {cruise_V} m/s, and slowing down saves fuel while speeding up costs it.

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
