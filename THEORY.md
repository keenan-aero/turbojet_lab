# THEORY.md: study guide for the Jet Engine Test Cell

This guide is for presenting the project. It walks through the model component by component (each with its equation, physical meaning, assumption and the code that implements it), derives the static-test TSFC identity and uses it to explain the TSFC trends, summarizes how the model is validated, and then covers the later features: the Combustor Lab, failures, the Budget Engine, costs and the diagrams. It ends with likely demo questions. Section numbers refer to SPEC.md; every number below comes from the model (`run_cycle`) or a cited source.

---

## 1. The model in one page

A turbojet is treated as a chain of steady-state, steady-flow (SSSF) devices. Air enters at the free stream (station 0), is slowed in the diffuser (0 → 2), compressed (2 → 3), heated by burning fuel (3 → 4), expanded through the turbine (4 → 5), which drives the compressor through the shaft, and expanded through the nozzle to ambient pressure (5 → 6). The whole model is `thermo/engine.py: run_cycle()`, a pure function from `EngineInputs` to a `CycleResult`.

**Assumptions (SPEC 4.1):**
- Steady flow.
- Ideal gases, by default the cold-air standard (cp = 1.005 kJ/(kg K), k = 1.4). An optional two-gas model gives the hot section cp = 1.148 and k = 1.333.
- Kinetic energy is negligible except at the inlet and the nozzle exit.
- Every device except the combustor is adiabatic.
- Combustion is heat addition η_b·LHV per kg of fuel.
- The turbine exactly drives the compressor (with mechanical efficiency η_m).
- The nozzle expands fully to ambient pressure.
- Ambient conditions come from the International Standard Atmosphere.

**The default engine** (SPEC 4.2: sea level, static, ṁ_a = 50 kg/s, r_p = 12, T4 = 1400 K, η_d 0.95, η_c 0.85, η_b 0.99, η_t 0.88, η_m 1, η_n 0.95):

| Station | T [K] | P [kPa] | Notes |
|---|---|---|---|
| 0, 2 | 288.15 | 101.33 | static, so no ram rise |
| 3 | 638.65 | 1215.9 | ideal 3s: 586.08 K |
| 4 | 1400.00 | 1215.9 | no combustor loss by default |
| 5 | 1055.89 | 386.4 | ideal 5s: 1008.97 K |
| 6 | 737.11 | 101.33 | V6 = 800.5 m/s |

Fuel-air ratio f = 0.01859, w_c = w_t = 352.3 kJ/kg, q_in = 791.3 kJ/kg. Thrust 40.77 kN, specific thrust 815.3 N s/kg, TSFC 22.80 g/(kN s), thermal efficiency 0.408.

---

## 2. Component by component

### Diffuser (0 → 2): `thermo/components.py: diffuser()`
$$T_2 = T_0 + \frac{V_0^2}{2 c_p \cdot 1000}, \qquad T_{2s} = T_0 + \eta_d (T_2 - T_0), \qquad P_2 = P_0\left(\frac{T_{2s}}{T_0}\right)^{k/(k-1)}$$
**Meaning:** the incoming air is brought nearly to rest, so its kinetic energy becomes enthalpy (the ram rise). This is free compression in flight; diffuser losses (η_d < 1) recover less pressure than an isentropic diffuser would. The factor 1000 converts V²/2 from J/kg to kJ/kg.
**Assumptions:** adiabatic; exit velocity negligible. In a static test T2 = T0 and P2 = P0.

### Compressor (2 → 3): `compressor()`
$$P_3 = r_p P_2,\quad T_{3s} = T_2\, r_p^{(k-1)/k},\quad T_3 = T_2 + \frac{T_{3s} - T_2}{\eta_c},\quad w_c = c_p (T_3 - T_2)$$
**Meaning:**
- Compression needs work and heats the air.
- A real compressor (η_c < 1) needs more work than an ideal one and delivers hotter air for the same pressure ratio: 638.65 K instead of 586.08 K here.
- That work, 352.3 kJ/kg, must be paid back by the turbine.

**Assumptions:** adiabatic; inlet and exit kinetic energy negligible; constant cp.

### Combustor (3 → 4): `combustor()`
$$\dot m_a c_{p,c} T_3 + \dot m_f \eta_b LHV = (\dot m_a + \dot m_f) c_{p,h} T_4 \;\Rightarrow\; f = \frac{c_{p,h} T_4 - c_{p,c} T_3}{\eta_b LHV - c_{p,h} T_4}$$
**Meaning:**
- T4 is set by the user (by the throttle), and the energy balance gives the fuel needed.
- Combustion is modeled as heat addition at constant pressure, with an optional fractional total-pressure loss: P4 = P3(1 − ΔP_b/P3).
- With fuel mass excluded (textbook mode), (1 + f) becomes 1.

**Assumptions:** heat addition, not chemistry; the Combustor Lab (§7) shows what that hides.

### Turbine (4 → 5): `turbine()`
$$(1+f)\, c_{p,h} (T_4 - T_5)\, \eta_m = w_c, \qquad T_{5s} = T_4 - \frac{T_4 - T_5}{\eta_t}, \qquad P_5 = P_4 \left(\frac{T_{5s}}{T_4}\right)^{k_h/(k_h-1)}$$
**Meaning:**
- The turbine takes out exactly the work the compressor needs, so T5 follows from the work balance.
- Its efficiency decides how much pressure that work costs: a worse turbine needs a bigger pressure drop, which leaves less for the nozzle.

**Assumptions:** adiabatic; all its work goes to the compressor (single shaft).

### Nozzle (5 → 6): `nozzle()`
$$T_{6s} = T_5 \left(\frac{P_0}{P_5}\right)^{(k_h-1)/k_h},\quad T_6 = T_5 - \eta_n (T_5 - T_{6s}),\quad V_6 = \sqrt{2 c_{p,h}\cdot 1000\,(T_5 - T_6)}$$
**Meaning:**
- The remaining pressure (P5/P0 = 3.81 here) expands the gas to ambient pressure, and the enthalpy drop becomes jet kinetic energy.
- If P5 ≤ P0 there is no jet: the engine cannot make thrust, which is flagged as physically invalid.

**Assumptions:** adiabatic; full expansion (P6 = P0, so no pressure thrust).

### Performance: `thermo/performance.py: compute_performance()`
$$F = \dot m_a\left[(1+f) V_6 - V_0\right],\quad TSFC = \frac{\dot m_f}{F},\quad \eta_{th} = \frac{\Delta \dot{KE}}{\dot m_f LHV},\quad \eta_p = \frac{F V_0}{\Delta \dot{KE}},\quad \eta_o = \eta_{th}\eta_p$$

The propulsive efficiency is undefined in a static test (V0 = 0, with no useful propulsive power yet), so the app shows "N/A (static test)" and η_o = 0.

### Entropy, T-s and P-v: `thermo/gas.py`
- **Entropy:** s − s0 = c_p ln(T/T0) − R_s ln(P/P0), with R_s = c_p(k − 1)/k.
- **Why R_s:** the spec's rounded cp, k and R are not exactly consistent, and R_s makes an isentropic process give exactly zero entropy change.
- **Entropy generation:** every adiabatic device generates entropy (compressor 0.086, turbine 0.046, nozzle 0.023 kJ/(kg K) here); the generation is zero only at unit efficiency (tested).
- **Diagrams:** the process paths are polytropic between the real end states, and the combustor is a constant-pressure (or linear-loss) heating path. The ideal points 3s, 5s and 6s are the hollow markers.

---

## 3. The static-test TSFC identity (tested in `tests/test_analytical.py`)

In a static test (V0 = 0) every term of the thrust is jet momentum, and the jet kinetic energy is the thermal efficiency times the fuel energy:
$$F = \dot m_e V_6, \qquad \eta_{th}\, \dot m_f\, LHV = \tfrac12 \dot m_e V_6^2 \quad\Rightarrow\quad TSFC = \frac{\dot m_f}{F} = \frac{V_6}{2\,\eta_{th}\, LHV}$$
(ṁ_e is the exit mass flow; LHV in J/kg.) For the default engine: 800.5/(2 × 0.4083 × 43 × 10⁶) = 22.80 g/(kN s), exactly the model's TSFC.

**What it explains** (numbers from `results/investigations_summary.md`):
- **Static TSFC has a minimum in T4 and then rises.**
  - Near the no-thrust limit, η_th falls toward zero like V6² while V6 falls only linearly, so TSFC shoots up.
  - Above the minimum, the jet speeds up faster than η_th improves: at r_p = 10, from the minimum (870 K) to 2000 K, V6 rises 204 % and η_th 77 %, so TSFC rises 72 %.
- **TSFC falls slightly on a hot day at a fixed T4.**
  - A hot day lowers the cycle temperature ratio T4/T0, and the jet slows more than η_th drops: at r_p = 12, +30 K gives V6 −4.4 % and η_th −2.4 %, so TSFC −2.1 %.
  - Thrust still falls, which is why hot days limit take-off weight.
- **Static TSFC rises with altitude at a fixed T4 and r_p.**
  - Colder air raises T4/T0, which speeds the jet up more than it improves η_th: sea level to 11 km, V6 +13.5 % and η_th +7.0 %, so TSFC +6.1 %.
  - In flight the ram drag changes the bookkeeping, and the identity no longer applies.

---

## 4. How the model is validated (`analysis/validation.py`, `results/validation_report.md`)

| Check | Result |
|---|---|
| Mass conservation | exact (residual 0) at 1000 random operating points |
| Whole-engine energy balance | relative residual ≤ 5.2 × 10⁻¹⁶ (including the shaft loss ṁ_a w_c(1/η_m − 1)) |
| Component energy balances | ≤ 9 × 10⁻¹³ kJ/kg; turbine and compressor power match to 2 × 10⁻¹⁵ |
| Second law | no negative entropy generation; zero exactly at unit efficiency |
| Ideal Brayton efficiency 1 − 1/r_p^((k−1)/k) | matched to 9 × 10⁻¹⁶ |
| Optimal pressure ratio (T4/T2)^(k/(2(k−1))) | matched to 6 × 10⁻⁸ |
| Textbook case (Borgnakke & Sonntag, 10th ed., Example 10.5) | T3, T5, T6, P5, w_c and V6 within 0.13 % of the book (tolerance 0.5 %; the book rounds and uses cp = 1.004) |
| Limiting behavior | thrust → 0 at the no-thrust T4; higher efficiencies never reduce thrust; altitude trend |
| Spool-up solver | RK45 and the exact solution agree to 1.5 × 10⁻⁸ |

The test suite (more than 1100 tests) also checks the UI's numbers against the model.

---

## 5. Parameter trends worth knowing (`results/investigations_summary.md`)

- **Pressure ratio:** specific thrust peaks: in the ideal cycle at (T4/T2)^(k/(2(k−1))), 12.1 at 1200 K and 24.7 at 1800 K. The real engine peaks lower (7.8 to 16.4) because losses grow with r_p. TSFC keeps falling past the thrust peak, so the smallest engine for a given thrust is not the most economical one.
- **T4:** thrust rises steadily (r_p = 10: 12.3 kN at 800 K to 56.9 kN at 2000 K), and the blade limit caps it.
- **Component efficiencies:** statically the compressor matters most (a compressor loss is paid twice: more work, and less pressure for the nozzle). At cruise the nozzle matters most.
- **Altitude:** with the air flow following density, a static engine keeps 34 % of its sea-level thrust at 11 km.
- **Gas model:** the two-gas model gives 1.4–28 % more thrust but 17–29 % higher TSFC. The cold-air standard understates fuel use, which is also the δ of the Combustor Lab (§7).
- **Spool-up:** first order; 63 % of the step in τ and 95 % in 3τ; no overshoot.

---

## 6. Spool-up, levels and the real-world modules

- **Spool-up** (`thermo/dynamics.py`, SPEC 5): T4 follows the throttle command as a first-order lag, T4_cmd = T4_idle + throttle·(T4_max − T4_idle), and the air flow follows the spool level. Each instant is a steady cycle (quasi-steady), so τ stands in for rotor inertia.
- **Levels** (SPEC 14): Explorer, Pilot and Engineer share one model; the lower levels hide inputs (held at the SPEC 4.2 defaults) and change the words and units, never the physics.
- **Real-world data** (`realworld/data.py`): every outside number has its source, year and an "approximate" flag, and is tested for completeness. Empirical rules live apart from the validated cycle and are labeled:
  - the take-off and cruise rules (`models.py`);
  - the creep-life rule (`blade_life.py`);
  - the combustor zones and flame table (`combustor_zones.py`, `flame_table.py`);
  - the Budget Engine's illustrative costs (`budget.py`).

---

## 7. Combustor Lab (SPEC 16)

### What the lab adds to the cycle

The cycle (`thermo/`) treats the combustor as one steady-flow energy balance:

$$\dot m_a\,c_{p,c}\,T_3 + \dot m_f\,\eta_b\,\mathrm{LHV} = (\dot m_a + \dot m_f)\,c_{p,h}\,T_4$$

It says how much heat goes in, not where. The Combustor Lab (`analysis/combustor_lab.py`, with sourced data in `realworld/`) opens the box. It shows how the air is split between the zones, how hot the flame really gets, why the turbine never sees that temperature, and when the flame goes out. The cycle itself is untouched: the lab calls `run_cycle` for every engine number it shows.

### The input is the fuel flow

In Free Play, T4 is the input and the cycle works out the fuel. In the lab the fuel flow is the input, and T4 follows from the same balance solved for T4:

$$T_4 = \frac{f\,\eta_b\,\mathrm{LHV} + c_{p,c}\,T_3}{(1+f)\,c_{p,h}}, \qquad f = \frac{\dot m_f}{\dot m_a}$$

Without fuel mass, (1 + f) becomes 1. The lab then runs the cycle at that T4 and at its own η_b, and the cycle computes exactly the lab's f (tested to 1e-12).

**Why this matters:** at a fixed T4, a lower η_b only makes the cycle burn more fuel to reach the same T4, so thrust even rises a little. A combustion-efficiency loss lowers thrust only when the fuel flow is what you hold fixed, as a pilot's throttle does.

### Zones and equivalence ratios

Default air split, from Seitzman's Georgia Tech AE 4451 notes (slide 4):

| Zone | Air share (typical) | Lab default |
|---|---|---|
| Primary: swirler and primary holes | 20–40 % | 20 % |
| Intermediate and wall cooling | 40–60 % | 60 % |
| Dilution | about 20 % | 20 % |

All the fuel enters the primary zone. Once a share X of the air is inside the liner, the local equivalence ratio is

$$\phi = \frac{f}{X\,f_{st}}, \qquad f_{st} = 0.068$$

The primary zone is at the low end of the typical range because this cycle's idle is very lean (overall φ = 0.093 at T4 = 900 K and r_p = 12). With 20 %, idle keeps φ_p = 0.46, above the lean limit. At full throttle φ_p = 1.37: a rich primary zone, which conventional rich-burn and RQL combustors use on purpose for stability (SPEC 16.7 item 4).

### Flame temperatures: chemical equilibrium from NASA data

Constant-cp heat addition is badly wrong near stoichiometric. At the default full-throttle point, the cycle's formula applied to the primary-zone mixture gives about 4190 K. Real flames peak near 2300–2500 K because:
- the products' cp rises with temperature;
- at flame temperatures CO2 and H2O partly dissociate into CO, H2, OH, H and O, which stores energy that is released again as the gas cools.

The lab uses chemical-equilibrium flame temperatures:
- **Method:** Gibbs free-energy minimization by Gordon & McBride's method (NASA RP-1311), the method of NASA's CEA program, written in `tools/flame_equilibrium.py`. It covers 14 product species (CO2, CO, H2O, H2, O2, N2, OH, H, O, NO, NO2, HO2, N, Ar).
- **Data:** NASA 7-coefficient polynomials (McBride, Gordon & Reno, NASA TM-4513).
- **Fuel:** the Jet A of NASA TP-2359: liquid CH1.9067 at 298.15 K, 18,600 Btu/lb.
- **Air:** dry air, the composition of CEA's "Air".
- **Validated** (`tests/test_flame_temperature.py`):
  - 14 Jet A points from NASA TP-2359 (inlet air 400–1150 K, 1–20 atm, φ 0.3–1.8), all within 0.7 K;
  - Marzouk's (2023) CEARUN values for stoichiometric methane-air and hydrogen-air, within 2.2 K for both equilibrium and complete combustion.
- **Table:** the app interpolates a table generated by the tool (`realworld/flame_table.json`): φ 0.02–2.8, air 200–1300 K, 0.1–50 atm.
- **Results:** the peak is at φ ≈ 1.05, slightly rich, and the temperature falls on both sides. The table stops at φ = 2.8 because near φ = 2.95 there is less oxygen than carbon, and real mixtures form solid soot.

### The exit correction δ = T4 − T_eq (plain language for the demo)

The lab's temperatures inside the combustor are real-gas equilibrium values. Its exit must still be exactly the cycle's T4, because the turbine downstream uses that T4. The two don't quite agree, and the gap is called δ:

- **Cold-air standard (cp = 1.005):** the cycle treats the hot gas as if it had the heat capacity of cool air. Real combustion products need more energy per degree. So the cycle reaches its T4 with **less fuel** than a real combustor would need.
  - Put that same fuel into a real-gas calculation and the fully mixed gas comes out cooler. At full throttle it is 1298 K instead of 1400 K, so δ = +102 K.
- **Two-gas model (cp = 1.148 hot):** the hot gas gets a larger cp, and the gap changes sign. At full throttle δ = −53 K: the cycle burns a little more fuel than equilibrium says it needs.
- **How the lab closes the gap:** it blends its downstream temperatures toward T4 in proportion to the air admitted after the primary zone. The gas leaving the dilution zone is then exactly T4, and the primary-zone flame stays a pure equilibrium value.
- **Say it in one line:** "δ is how far the textbook's constant-cp assumption is from real combustion chemistry, for this fuel flow. The lab shows it rather than hiding it."

### Where the heat is, not how much

Each zone burns what its air allows, up to stoichiometric:
- With a lean primary zone, all the heat is released there.
- With a rich one, the rest is released in the intermediate zone as the extra air arrives. This is why the hottest gas moves downstream and the flame gets longer.

The heat added up over the zones is always $\dot m_f\,\eta_b\,\mathrm{LHV}$, and the mixed-out exit is always T4, whatever the split (tested). Changing the split moves the heat; it doesn't change the total.

### Pressure loss drives the air through the holes

- **The loss itself:** the ideal cycle burns at constant pressure, and Free Play's default ΔP_b/P3 is 0. Real combustors lose about 5 % (annular), 6 % (can-annular) or 7 % (can) of P3 (Seitzman, slide 10). The lab starts at 5 %.
- **How the lab places it:** the whole loss is taken across the liner wall:
  - the air in the annulus outside the liner is at P3;
  - the gas inside the liner is at P4 = P3(1 − ΔP/P3);
  - the pressure difference pushes the air through each row of holes at about the ideal orifice speed $V = \sqrt{2\,\Delta P/\rho_3}$, which is about 135 m/s at the default point.
- **At zero loss nothing pushes air through the holes.** The constant-pressure combustor is an idealization of a device that only works because it loses a few percent of its pressure.
- **What this costs:** the loss lowers P4, so the turbine and nozzle get a smaller expansion ratio and thrust drops a little. The fuel flow and T4 stay the same.

### Lean blowout and rich running

**Lean side.** Premixed jet fuel and air cannot sustain a flame below φ ≈ 0.35–0.43 at typical T3 (Seitzman, slide 4).
- The lab applies this band to the primary zone: combustion efficiency stays at its design value above 0.43, falls across the band, and reaches zero (flameout) at 0.35.
- The shape of the fall between those two sourced ends is illustrative.
- The lower efficiency goes into the cycle as η_b, so T4 and thrust drop.
- At flameout there is no heat release and no steady operating point, so the lab shows no engine numbers.
- Real spray flames held by recirculation can burn somewhat leaner on a zone average, so the limit is approximate.

**Rich side.** The warnings come straight from stoichiometry:
- φ_p > 1 is a caution: soot and CO form in the primary zone and burn out downstream.
- Still rich after the intermediate air is critical: smoke and unburned fuel leave the combustor.
- The cycle's own checks still apply: f above stoichiometric, and T4 above the blade limit (overtemperature).
- The soot in the drawing is qualitative; the lab computes no smoke number.

### What the animation shows (and what it does not compute)

The cross-section only plays model states. A control change sends 12 complete model evaluations from the old setting to the new one, and "Go lean" and "Go rich" send 40. Every number printed on the drawing comes from one of those states. The motion follows the model:
- **Air particles:** speeds scale with the volume flow $\dot m/\rho_3$ and with continuity through the drawn passages.
- **Hole jets:** speed scales with $\sqrt{2\Delta P/\rho_3}$, and there are no jets at zero loss.
- **Fuel spray:** density scales with the fuel flow, and a share 1 − (efficiency factor) of the droplets passes through unburned.
- **Flame:** it reaches the model's flame length and takes its colors from the model's temperature profile.

The drawing's proportions and hole positions are illustrative, and the soot is qualitative.

### What the lab does not model

- **Pattern factor:** the hot streaks at the exit, (T_max − T4)/(T4 − T3). A one-dimensional zone model has a perfectly mixed exit, so the pattern factor needs a sourced correlation and combustor geometry the lab doesn't invent. It is explained but not computed.
- **Residence time:** "a few milliseconds" (Seitzman, slide 2). Computing it needs the combustor volume.
- **The rest:** no chemical kinetics, no evaporation model and no NOx.

### Sources

- J. M. Seitzman, *Aircraft Combustors*, Georgia Tech AE 4451 lecture notes (2020), slides 2, 4 and 10.
- R. E. Jones, A. M. Trout, J. D. Wear and B. J. McBride, *Combustion Gas Properties I: ASTM Jet A Fuel and Dry Air*, NASA TP-2359 (1984).
- B. J. McBride, S. Gordon and M. A. Reno, *Coefficients for Calculating Thermodynamic and Transport Properties of Individual Species*, NASA TM-4513 (1993).
- S. Gordon and B. J. McBride, *Computer Program for Calculation of Complex Chemical Equilibrium Compositions and Applications*, NASA RP-1311 (1994).
- O. A. Marzouk, "Adiabatic Flame Temperatures for Oxy-Methane, Oxy-Hydrogen, Air-Methane, and Air-Hydrogen Stoichiometric Combustion using the NASA CEARUN Tool, GRI-Mech 3.0 Reaction Mechanism, and Cantera Python Package", *Eng. Technol. Appl. Sci. Res.* 13(4), 11437–11444 (2023).

---

## 8. Failure modes, the blade-life meter and the Failure Simulator (SPEC 14.7.4)

### Creep and the blade-life meter

Turbine blades spin under large centrifugal stress at temperatures close to their material limit, so they slowly stretch (creep). Creep life is extremely sensitive to temperature. The rule of thumb used here is "a temperature increase of about 15 °C reduces the creep life of a part by half" (TU Graz Aeroengine Safety, 12.5.1), so

$$\text{life-use rate} = 2^{(T_4 - T_{limit})/15\,\mathrm{K}}$$

compared with running exactly at the blade limit.

Examples:
- 15 K over the limit uses life twice as fast; 45 K over, 8 times as fast (the source says "about a factor of 10").
- The default engine at full throttle (1400 K against the 1650 K limit) uses life at less than 1/1000 of the rate at the limit.
- The fuel-control fault in the simulator (1800 K) gives 2^10 ≈ 1000 times. That extrapolates the rule well beyond the 45 K the source illustrates, so read it as "enormously faster", not as a precise number.

**Limits:** the rule is applied to the gas temperature T4, assuming the blade cooling is unchanged, so metal and gas rise together. Real lives depend on stress, cooling and the particular alloy, and the source notes about 50 % scatter. A Larson-Miller calculation would need superalloy data at blade service stress, which was not found in a public source. The meter therefore shows relative rates, not hours.

### What the steady model can and cannot show

| Failure | How the app shows it | Why |
|---|---|---|
| Overtemperature | T4 above the limit: warning, life meter, fuel-control fault | T4 is a model input |
| Flameout, fuel starvation | the engine shuts down; the Combustor Lab shows the lean blowout | no heat means no steady operating point |
| Bird strike / FOD | compressor efficiency drops (0.85 to 0.69): T3 up, thrust down, TSFC up | efficiency is a model input |
| Turbine or nozzle damage | efficiency drops: P5 falls (turbine) or T6 rises (nozzle) | efficiency is a model input |
| Stall and surge | explained only | the model has no compressor map |
| Bearings, icing | explained only | no oil system, water or ice in the model |

**Station signatures used by "What Went Wrong?":**
- **Bird strike:** T3 rises at the same P3, because a worse compressor heats the air more for the same pressure ratio.
- **Fuel-control fault:** T4 rises.
- **Turbine damage:** T5 is unchanged, because the turbine still supplies the same compressor work, but P5 falls, because a worse turbine needs a larger pressure drop for that work.
- **Nozzle damage:** only T6 changes; the exit is hotter and slower.

Each failure moves a different set of readings (tested).

---

## 9. Reading the live T-s and P-v diagrams (SPEC 16.5)

When a setting changes, the old cycle stays as a faint ghost and the new steady cycle is drawn the way it is drawn on a board: diffuser 0 → 2, compression 2 → 3, heat addition 3 → 4, expansion in the turbine 4 → 5 and in the nozzle 5 → 6. Each state and ideal point (3s, 5s, 6s) appears as the pen reaches it. The pen follows the model's own process paths, which are polytropic, with a constant-pressure combustor.

While the engine spools up, hollow dots show where each station actually is at that moment. They move toward the drawn cycle and land on it when the engine settles. Use "Replay drawing" to watch it again; 0.5× is good for a lecture-style walk-through.

The rules the drawing follows (final round, SPEC Rev 21):
- **Axes first.** When the pen starts, the axes are set to fit both the previous cycle and the new one, and they do not move until the next drawing starts. A throttle change keeps the axes already on screen when both cycles fit; a design change (pressure ratio, T4 max, altitude and so on) sets them once, before the pen moves. Nothing is stretched or blended from one cycle into the other.
- **A steady pen.** Each process gets a share of the 2.5 s (at 1×) in proportion to its length on screen, averaged over the T-s and P-v diagrams, so both diagrams reach each state at the same moment. On a test stand (V0 = 0) the diffuser has no length and takes no time.
- **Changes in a row.** The pen waits until no new cycle has arrived for 250 ms, then draws the final one once. A change during a drawing restarts it cleanly for the newest cycle; the ghost is always the last cycle that was drawn to the end.
- **Same cycle, same drawing.** A rerun that sends the same cycle (recognized by a hash of its path data), a trip to another page and back, or a level switch leaves the drawing as it was.
- **Reduced motion.** If the computer asks for reduced motion, the cycle appears at once. The "Animate drawing" button next to "Replay drawing" turns the pen back on for a demonstration.

---

## 10. The Budget Engine and what it takes to build an engine (SPEC 14.7.2, 14.7.3)

**What is real and what is illustrative.**
- **Real:** the physics. Every thrust, TSFC and temperature is `run_cycle` at full throttle, sea level, 50 kg/s. Fuel cost uses the sourced jet fuel price and Jet A density.
- **Real:** the ordering. Hotter-running blades, better compressor and turbine aerodynamics, and more compressor stages each cost more.
- **Illustrative:** the cost numbers and the size of each technology step. Real engine and part costs are not public, so cost is a relative index.
- **Illustrative:** the blade limits of 1300, 1500, 1650 and 1750 K, anchored to this app's own 1650 K default.
- **Illustrative:** the efficiency levels, and a pressure ratio of 1.3 per compressor stage.

**The tradeoff it teaches.**
- **More stages (higher r_p):** better thermal efficiency, so lower TSFC. Thrust peaks and then falls at a fixed T4, because the compressor work grows.
- **Hotter blades (higher T4):** more specific thrust. At this T4, TSFC also rises because the jet gets faster (the static identity TSFC = V6/(2 η_th LHV)).
- **Better components:** both thrust and TSFC improve.

The cheapest engines therefore burn the most fuel per hour for the least thrust, and the good designs sit on the lower edge of the build-cost against fuel-cost cloud. Each mission has exactly one combination that meets its targets (tested).

**What it takes to build** is general engineering practice, plus a few sourced figures:
- titanium for the cool front of the compressor and nickel superalloys for the hot end;
- single-crystal, investment-cast turbine blades with cooling passages and yttria-stabilized zirconia thermal-barrier coatings (NASA);
- additive manufacturing: GE's 3D-printed LEAP fuel nozzle tip (more than 20 parts to one, 25 % lighter, five times as durable; manufacturer claims);
- blade cost: about 30 % of an industrial gas turbine's cost, the closest public figure; aero-engine numbers are not public.

The systems the cycle model leaves out are bearings and lubrication, fuel pumps and nozzles, ignition, the starter, sensors and the FADEC.

---

## 11. Operating cost and CO2 (SPEC 14.7.1)

- **Fuel cost per hour:** $\dot m_f$ × 3600 s/h ÷ ρ_JetA × price, using the sourced jet fuel price (adjustable) and the Jet A density.
- **CO2 per hour:** $\dot m_f$ × 3600 × 3.16 kg CO2 per kg of fuel (ICAO).
- **Cost per unit thrust:** TSFC × price per kilogram. For the same thrust, every percent of TSFC saved is a percent of fuel cost saved, which is why airlines pay for engines with lower TSFC.

**Fuel for the Trip** is a simple trip model:
- take-off needs thrust ≥ 0.2229 × weight (the Rev 8 rule);
- level cruise needs thrust = drag = weight / (L/D), with L/D = 17.7, a Boeing 747 in cruise (Wikipedia);
- each phase burns the model's fuel flow for an illustrative time.

The plane, the tank and the phase times are made up and labeled as such; the thrust and fuel flow are the cycle's.

---

## 12. Likely demo questions

**Why does thrust have a maximum with pressure ratio?**
At low r_p there is little expansion, so the cycle is inefficient. At high r_p the compressor heats the air so much that little heat can be added before T4 is reached, and the compressor work eats the turbine's output. Specific thrust peaks between those extremes: in the ideal cycle at r_p,opt = (T4/T2)^(k/(2(k−1))) (validated to 6 × 10⁻⁸), lower for the real engine.

**Why is propulsive efficiency undefined in a static test?**
η_p = F·V0/ΔKE. At V0 = 0 the engine does no propulsive work yet: the numerator is zero and there is no motion to be efficient about. The app shows "N/A" instead of dividing, and η_o = 0.

**How do you know energy is conserved?**
The whole-engine balance, ṁ_a(c_p T0 + V0²/2000) + ṁ_f η_b LHV = ṁ_out(c_p T6 + V6²/2000) + shaft loss, closes to 5 × 10⁻¹⁶ relative over 1000 random operating points for both gas models. Every device balance closes too. The Combustor Lab's zone-by-zone energy sum also reproduces T4 exactly.

**Why does TSFC go up when T4 rises, if hotter is better?**
TSFC = V6/(2 η_th LHV) in a static test. Raising T4 speeds the jet up faster than it improves the thermal efficiency, so each newton costs more fuel even though the engine makes more of them. Hotter buys thrust per kilogram of air, not fuel economy.

**Why does a hot day cost thrust?**
Warmer air needs more compressor work (w_c ∝ T2), and with T4 capped less heat can be added. The jet slows, and with density-scaled air flow there is also less air. A +30 K day costs 4–6 % of thrust at a fixed air flow.

**Why is the real primary-zone flame not 4,000 K like the formula says?**
Constant-cp heat addition ignores dissociation and the rising heat capacity of hot gas. The equilibrium calculation (NASA data, validated against NASA TP-2359 within 0.7 K) peaks near 2,500 K, slightly rich. The dilution air then brings the gas down to T4 so the turbine survives.

**What is δ in the Combustor Lab?**
It is the difference between the cycle's T4 and the equilibrium temperature of the same fuel and air fully mixed. It measures how far the textbook's constant-cp assumption is from real combustion: +102 K for cold air at full throttle (the cycle burns too little fuel for its T4) and −53 K for the two-gas model.

**Why does a combustor need a pressure drop?**
The liner pressure drop is what pushes the cooling and dilution air through the holes (jets at about √(2ΔP/ρ) ≈ 135 m/s at 5 %). At zero loss nothing drives the air in. The ideal constant-pressure combustor is an idealization of a device that only works because it loses a few percent of its pressure.

**Why is the turbine the most expensive and the most critical part?**
It runs in gas hotter than its metal could survive uncooled. Creep life roughly halves for every 15 K hotter (TU Graz Aeroengine Safety), so single-crystal blades, internal cooling and thermal-barrier coatings are needed, and a fuel-control fault that overheats it is a serious failure.

**What would you add next?**
A compressor map (to predict stall and surge and the real operating line), real-gas properties throughout the cycle, cooling-air bleed, and a two-spool turbofan.

## 13. Test Flight: flying the engine (SPEC 17)

### 13.1 The engine in flight (`analysis/flight_table.py`)

The browser needs the engine's thrust 60 times a second and cannot call `run_cycle`, so Python tabulates the engine once and the browser interpolates.

- **Air flow.** The compressor swallows a roughly fixed volume, so the mass flow follows the density at its face: m_dot = m_dot_design * spool * rho_02/rho_SL, with rho_02 = P_02/(R*T_02) from the cycle's own station 2. At rest this is the ambient density, as on Fly the Engine. At speed, ram compression adds to it: about 37 % more air than at rest at 11 km and 250 m/s.
- **Why the table does not hold thrust.** Interpolating thrust directly is about 5 % wrong between altitudes, because density curves with height. The table holds the fuel-air ratio f and the jet term V6^2, which are smooth, and rebuilds F = m_dot*((1 + f)*V6 - V0). The speed axis is even in V^2, because ram effects follow V^2/2.
- **Accuracy.** The table is refined until its error against `run_cycle` at 120 random points is under 0.4 %; the requirement is 0.5 %. Where thrust is under 10 % of the static value the error is measured against the static thrust, because thrust passes through zero there.
- **Above 11 km** the standard temperature is constant and the cycle depends on pressure only through ratios, so every per-kilogram value is constant; only the density keeps falling.
- **Limits.** Subsonic, no inlet shocks, pressure ratio and efficiencies fixed at every condition, and no compressor map, so no engine stall or surge. A flameout gives no thrust, and windmilling drag is left out.

### 13.2 The aircraft (`realworld/aircraft.py`, `realworld/flight_model.py`)

An empirical model, kept apart from the cycle. The jet is illustrative, built from typical values:

| Quantity | Value | Source |
|---|---|---|
| Takeoff mass, fuel | 14,000 kg, 5,000 kg | illustrative mass (First Flight); fuel share from the Hawker 800XP table, AOPA Pilot |
| Wing loading | 366 kg/m^2 (S = 38.3 m^2) | the same table |
| Drag polar | C_D = 0.015 + 0.08*C_L^2, AR 5.92 | Anderson, *Aircraft Performance and Design*, Ex. 5.1 |
| Lift slope | 4.43 per radian, zero lift at -2.2 deg | Anderson, Eq. 2.15 with the NACA 2412 section |
| C_L,max | 1.6 | Roskam's business-jet ranges, in Scholz's lecture notes |
| Friction | 0.04 rolling, 0.4 braking, 0.07 grass | Anderson, Table 6.1 |
| Hard landing | sink above 10 ft/s | 14 CFR 25.473 |
| Drag rise | Korn equation, Lock's fourth-power law | Mason, *Configuration Aerodynamics*, Ch. 7 |
| Runway | 5,000 ft | FAA AC 150/5325-4B, Ch. 3 |

Sweep, thickness, the lift past the stall, the runway width and the crash limits are illustrative choices, named as such in the code.

**Equations.** Along the path, m*dV/dt = T*cos(alpha) - D - W*sin(gamma). Across it, lift, bank and weight turn the velocity. On the ground the wheels carry what lift does not and drag with mu*N.

**Checks** (`tests/test_flight_model.py`): level flight (lift = weight, thrust = drag), stall speed sqrt(2W/(rho*S*C_L,max)), climb rate (T - D)*V/W, glide ratio = L/D after a flameout, turn rate g*tan(phi)/V, and stopping distance, each within 2 % or close to it. The JavaScript twin is compared with the Python one in a headless browser, including a whole flight (`tests/test_browser_flight.py`).

**What the model shows.** With full tanks and one engine, the default engine lifts off after about 1,100 m; the weakest Budget Engine runs off the end of the 1,524 m runway, but flies with a light fuel load or as a pair.

**Handling is arcade.** The stick asks for a load factor, and the aircraft holds its path when the stick is centered. Flaps, gear, wind, ground effect and a second engine's mass are left out. A limiter cuts power as Mach 0.85 approaches: that is the model's validity limit, not a property of the engine.

### 13.3 Can it take off? (`flight_model.takeoff_check`)

Before the flight, Python flies one full-throttle takeoff with the same equations on an endless runway: it pulls up at 97 % of the speed where the rotated wing carries the weight (L + T sin(alpha) = W) and notes where the wheels leave the ground. The verdict compares that distance with the 1,524 m runway.

- **Too long a roll:** the acceleration is a = (T - D - mu N)/m, so a small thrust-to-weight ratio needs a long distance to reach the same speed (about V^2/(2a)).
- **Stuck:** drag grows with V^2, so a weak engine reaches a speed where T = D + mu N before the wings can carry the weight.
- **No static thrust:** the turbine takes so much from the gas to drive the compressor that P5 <= P0.

An empty tank is a flameout: no fuel, no thrust, and the power level decays with the spool time constant. Windmilling drag is left out, so the glide is slightly optimistic.

### 13.4 Missions and their debriefs (`game/flight_missions.py`, `game/flight_pilots.py`)

**Who computes what.** The browser flies and sends one row a second: position, speed, path angle, power, fuel and the exact touchdown. Python decides from that log whether the goal was met and computes every engine number in the debrief again with `run_cycle`. The time speed-up runs more of the same fixed steps per frame, so it changes nothing in the result.

**The reference flights.** A scripted pilot flies the same equations with the same engine and load at several steady speeds, and the flight that burns least is the "best". It is the best of those flights, not a proven optimum.

**Why thrust falls in the climb.** F = m_dot * (specific thrust), and m_dot follows the density at the compressor face. With the default engine at full throttle, thrust goes from 40.8 kN at rest at sea level to about 13.7 kN at 11 km and 190 m/s, where the density is 30 % of the sea-level value. The step at the start of the debrief's chart is ram drag: the engine loses m_dot*V0 while the aircraft speeds up on the runway.

**Why there is a best climb speed.** The climb rate is (T - D)*V/W. Too slow, and V is small; too fast, and parasite drag (proportional to V^2) eats T - D.

**Why there is a best cruise speed.** The fuel per distance in level flight is TSFC*D/V. Induced drag dominates at low speed and parasite drag at high speed. Extra kinetic energy also costs fuel, about TSFC*(m*(V^2 - V_best^2)/2)/V, so the debrief of a fast cruise states that part separately. It is an estimate: the two parts explain most of the extra fuel, not exactly all of it.

**Why landing is hard.** At idle (T4 = 700 K) the engine still makes thrust. A path steeper than (D - T_idle)/W speeds the aircraft up, and the braking distance grows with V^2.
