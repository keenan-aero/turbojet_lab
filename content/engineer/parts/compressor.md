<!-- Engineer part page: the compressor (SPEC 15.3). -->

## summary
Compressor, stations 2 -> 3: adiabatic compression by r_p, with isentropic efficiency eta_c.

## notes
w_c = cp_c (T3 - T2) is paid by the turbine through the shaft. A lower eta_c raises T3 for the same pressure ratio, so w_c and the entropy generation both rise, and the turbine must take more from the gas.

## limits
Compressor discharge temperature: a caution above T3 = {T3_limit} K (code compressor_discharge_hot). Stall and surge are not simulated by the steady model.

## key_idea
Pressure costs work, w_c = c_p,c (T3 - T2), and the turbine must pay it back.

## meaning
The compressor raises the pressure to P3 = {P3} kPa and, in doing so, heats the air to T3 = {T3} K, more than the ideal T3s = {T3s} K because of its losses. That costs w_c = {w_c} kJ per kg of air, which the turbine must supply. A higher r_p raises T3 and w_c: more work for the turbine, so a lower T5 and less energy left for the nozzle, but a higher cycle efficiency, which is why thrust first rises and then falls as r_p increases. A worse compressor (lower eta_c) needs more work for the same pressure.

## build
Front stages run cool, so their blades and disks are usually titanium alloy (strong and light); the hotter rear stages need nickel alloys or steel. Blades are forged and precision-machined, and many modern stages are blisks (blades and disk in one piece), machined from solid or joined by friction welding.
