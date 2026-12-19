/*
 * Test Flight: the flight model in the browser (SPEC 17.5), without any drawing code.
 *
 * The twin of realworld/flight_model.py, step for step and with the same names; the
 * comments there explain the equations and tests/test_browser_flight.py compares the two.
 * Every number (aircraft, atmosphere, handling, engine table) comes from Python in the
 * payload, so nothing is stated twice. The engine table is interpolated as in
 * analysis/flight_table.py.
 */
window.TC_FLIGHT_PHYSICS = (function () {
  "use strict";

  function clamp(value, low, high) { return Math.min(Math.max(value, low), high); }

  function approach(value, target, dt, time) { return target + (value - target) * Math.exp(-dt / time); }

  // --- Atmosphere (thermo/atmosphere.py) -----------------------------------------------------------
  function ambient(atm, h) {
    if (h <= atm.h_tropopause) {
      var T = atm.T_sl - atm.lapse * h;
      return { T: T, P: atm.P_sl * Math.pow(T / atm.T_sl, atm.exponent) };
    }
    return { T: atm.T_strat, P: atm.P_trop * Math.exp(-(h - atm.h_tropopause) / atm.scale_height) };
  }

  function air(atm, h) {
    var now = ambient(atm, h);
    return { rho: now.P / (atm.R * now.T), sound: Math.sqrt(atm.k * atm.R * 1000 * now.T) };
  }

  // --- Engine table (analysis/flight_table.py) ------------------------------------------------------
  function cell(position, count) {
    var at = clamp(position, 0, count - 1);
    var low = Math.min(Math.floor(at), count - 2);
    return [low, at - low];
  }

  function cells(engine, shape, power, h, V) {
    var speed = V / engine.speed_max;
    return [cell(power * (shape[0] - 1), shape[0]), cell(h / engine.altitude_top * (shape[1] - 1), shape[1]),
      cell(speed * speed * (shape[2] - 1), shape[2])];
  }

  function interpolate(values, shape, at) {
    var total = 0;
    for (var di = 0; di < 2; di++) {
      for (var dj = 0; dj < 2; dj++) {
        var base = ((at[0][0] + di) * shape[1] + at[1][0] + dj) * shape[2] + at[2][0];
        total += (di ? at[0][1] : 1 - at[0][1]) * (dj ? at[1][1] : 1 - at[1][1])
          * ((1 - at[2][1]) * values[base] + at[2][1] * values[base + 1]);
      }
    }
    return total;
  }

  function T4_of(engine, power) {
    if (engine.T4_max <= engine.T4_idle) return engine.T4_max;
    return engine.T4_idle + clamp(power, 0, 1) * (engine.T4_max - engine.T4_idle);
  }

  function spool(engine, power) {
    if (engine.T4_max <= engine.T4_idle) return engine.spool_max;
    return clamp(engine.spool_min + (engine.spool_max - engine.spool_min) * power, engine.spool_min, engine.spool_max);
  }

  // One engine at a flight condition: thrust [N], flows [kg/s], T4 [K], TSFC [g/(kN*s)].
  function engineAt(engine, atm, power, h, V) {
    var shape = engine.shape;
    var at = cells(engine, shape, power, h, V);
    var f = interpolate(engine.f, shape, at);
    var X = interpolate(engine.jet, shape, at);
    var low = at[1][0] * shape[2] + at[2][0];
    var high = low + shape[2];
    var ram = (1 - at[1][1]) * ((1 - at[2][1]) * engine.ram[low] + at[2][1] * engine.ram[low + 1])
      + at[1][1] * ((1 - at[2][1]) * engine.ram[high] + at[2][1] * engine.ram[high + 1]);
    var rho = air(atm, h).rho;
    var m_dot_a = engine.m_dot_design * spool(engine, power) * ram * rho / atm.rho_sl;
    var thrust = m_dot_a * ((engine.fuel_mass ? 1 + f : 1) * Math.sqrt(Math.max(X, 0)) - V);
    var fuel = f * m_dot_a;
    return { thrust: thrust, m_dot_a: m_dot_a, m_dot_f: fuel, T4: T4_of(engine, power), f: f, jet: X > 0,
      tsfc: thrust > 0 ? fuel * 1e6 / thrust : null };
  }

  // The display values (station temperatures, entropies above ambient) at a flight condition.
  function detailAt(engine, power, h, V) {
    var at = cells(engine, engine.detail_shape, power, h, V);
    var result = {};
    Object.keys(engine.detail).forEach(function (name) {
      result[name] = interpolate(engine.detail[name], engine.detail_shape, at);
    });
    return result;
  }

  // --- Aerodynamics -----------------------------------------------------------------------------------
  function liftCoefficient(craft, alpha) {
    var linear = craft.lift_slope * (alpha - craft.alpha_zero);
    if (Math.abs(linear) <= craft.CL_max) return linear;
    var past = (Math.abs(linear) - craft.CL_max) / craft.lift_slope;
    var share = Math.max(1 - (1 - craft.stalled_lift) * past / craft.stall_span, craft.stalled_lift);
    return (linear < 0 ? -1 : 1) * craft.CL_max * share;
  }

  function waveDrag(craft, CL, mach) {
    var c = Math.cos(craft.sweep);
    var M_dd = craft.korn / c - craft.thickness / (c * c) - Math.abs(CL) / (10 * c * c * c);
    var M_crit = M_dd - Math.pow(0.1 / 80, 1 / 3);
    return mach > M_crit ? 20 * Math.pow(mach - M_crit, 4) : 0;
  }

  function stallAngle(craft) { return craft.alpha_zero + craft.CL_max / craft.lift_slope; }

  // --- State and one step -----------------------------------------------------------------------------------
  function state(values) {
    var base = { t: 0, x: 0, y: 0, h: 0, V: 0, gamma: 0, chi: 0, bank: 0, alpha: 0, hold: 0, power: 0, fuel: 0,
      on_ground: true, lit: true, crashed: false, stalled: false, limited: false, overrun: false, touchdown: null,
      thrust: 0, drag: 0, lift: 0, fuel_flow: 0, mach: 0, load: 1 };
    Object.keys(values || {}).forEach(function (key) { base[key] = values[key]; });
    return base;
  }

  function touch(craft, s, height) {
    if (s.h > height || (s.h === height && s.gamma >= 0)) return; // the second case is the lift-off step
    var sink = -s.V * Math.sin(s.gamma);
    s.h = height;
    var landable = Math.abs(height) < 0.5;
    s.touchdown = { sink: sink, V: s.V, x: s.x, y: s.y, bank: s.bank, hard: sink > craft.sink_limit };
    if (sink > craft.sink_crash || Math.abs(s.bank) > craft.bank_crash || !landable) {
      s.crashed = true;
      s.V = 0;
      return;
    }
    s.on_ground = true;
    s.V *= Math.cos(s.gamma);
    s.gamma = s.hold = s.bank = 0;
    s.stalled = false;
  }

  // flight: { aircraft, engine, engines, handling, atmosphere }; ground(x, y) is the terrain height.
  function step(flight, s, controls, dt, ground) {
    if (s.crashed) return s;
    var craft = flight.aircraft;
    var feel = flight.handling;
    var atm = flight.atmosphere;
    var G = atm.g;
    var now = air(atm, s.h);
    var V = s.V;
    var mach = s.mach = V / now.sound;

    var allowed = clamp((craft.mach_max - mach) / feel.limiter_band, 0, 1);
    s.limited = controls.throttle > allowed;
    s.lit = s.lit && s.fuel > 0;
    var target = s.lit ? Math.min(controls.throttle, allowed) : 0;
    s.power = approach(s.power, target, dt, flight.engine.tau);
    var thrust = 0;
    var fuelFlow = 0;
    if (s.lit) {
      var point = engineAt(flight.engine, atm, s.power, s.h, V);
      thrust = flight.engines * point.thrust;
      fuelFlow = flight.engines * point.m_dot_f;
    }
    var mass = craft.empty_mass + s.fuel;
    s.fuel = Math.max(s.fuel - fuelFlow * dt, 0);
    var weight = mass * G;
    var force = 0.5 * now.rho * V * V * craft.wing_area;
    var stick = Math.abs(controls.pitch) > feel.stick_dead ? controls.pitch : 0;

    var topAlpha = stallAngle(craft) + craft.stall_span;
    var wanted;
    if (s.on_ground) {
      s.bank = 0;
      wanted = feel.alpha_ground + Math.max(stick, 0) * clamp(V / feel.rotate_speed, 0, 1) * feel.alpha_rotate;
    } else {
      if (Math.abs(controls.roll) > feel.stick_dead) {
        s.bank = clamp(s.bank + controls.roll * feel.roll_rate * dt, -feel.bank_max, feel.bank_max);
      } else if (controls.level) {
        s.bank = approach(s.bank, 0, dt, feel.level_time);
      }
      var load = Math.cos(s.gamma) / Math.cos(s.bank);
      if (stick) {
        s.hold = s.gamma;
        load += stick * (stick > 0 ? feel.pull_up : feel.push_down);
      } else {
        if (controls.level) s.hold = approach(s.hold, 0, dt, feel.level_time);
        load += V / G * (s.hold - s.gamma) / feel.hold_time / Math.cos(s.bank);
      }
      load = clamp(load, feel.load_min, feel.load_max);
      var CL_wanted = (load * weight - thrust * Math.sin(s.alpha)) / Math.max(force, 1);
      wanted = clamp(craft.alpha_zero + CL_wanted / craft.lift_slope, 2 * craft.alpha_zero - topAlpha, topAlpha);
    }
    s.alpha = approach(s.alpha, wanted, dt, feel.alpha_lag);

    var CL = liftCoefficient(craft, s.alpha);
    var CD = craft.CD0 + craft.k * CL * CL + waveDrag(craft, CL, mach)
      + feel.overspeed_drag * Math.max(mach - craft.mach_max, 0);
    var lift = force * CL;
    var drag = force * CD;
    var up = lift + thrust * Math.sin(s.alpha);
    var along = thrust * Math.cos(s.alpha) - drag;
    s.stalled = !s.on_ground && s.alpha > stallAngle(craft);

    if (s.on_ground) {
      var wheels = Math.max(weight - up, 0);
      var onRunway = s.x >= 0 && s.x <= craft.runway_length && Math.abs(s.y) <= craft.runway_width / 2;
      s.overrun = !onRunway;
      var friction = onRunway ? (controls.brake ? craft.mu_brake : craft.mu_roll) : craft.mu_grass;
      var resist = friction * wheels;
      s.V = V > 0 || along > resist ? Math.max(V + (along - resist) / mass * dt, 0) : 0;
      s.chi += controls.roll * feel.steer_rate * clamp(V / 10, 0, 1) * dt;
      s.gamma = s.hold = 0;
      s.h = ground(s.x, s.y);
      if (up > weight) s.on_ground = s.overrun = false;
    } else {
      var safe = Math.max(V, 1);
      s.V = Math.max(V + (along / mass - G * Math.sin(s.gamma)) * dt, 1);
      s.gamma += (up * Math.cos(s.bank) - weight * Math.cos(s.gamma)) / (mass * safe) * dt;
      s.gamma = clamp(s.gamma, -feel.climb_max, feel.climb_max);
      s.chi += up * Math.sin(s.bank) / (mass * safe * Math.cos(s.gamma)) * dt;
      s.h += s.V * Math.sin(s.gamma) * dt;
    }
    var distance = s.V * Math.cos(s.gamma) * dt;
    s.x += distance * Math.cos(s.chi);
    s.y += distance * Math.sin(s.chi);
    s.t += dt;
    if (!s.on_ground) touch(craft, s, ground(s.x, s.y));
    s.thrust = thrust;
    s.drag = drag;
    s.lift = lift;
    s.fuel_flow = fuelFlow;
    s.load = up / weight;
    return s;
  }

  return { step: step, state: state, engineAt: engineAt, detailAt: detailAt, air: air, ambient: ambient,
    stallAngle: stallAngle, clamp: clamp, approach: approach, T4_of: T4_of };
})();
