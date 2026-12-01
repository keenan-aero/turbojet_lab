<!-- Engineer part page: the compressor (SPEC 15.3). -->

## summary
Compressor, stations 2 -> 3: adiabatic compression by r_p, with isentropic efficiency eta_c.

## notes
w_c = cp_c (T3 - T2) is paid by the turbine through the shaft. A lower eta_c raises T3 for the same pressure ratio, so w_c and the entropy generation both rise, and the turbine must take more from the gas.

## limits
Compressor discharge temperature: a caution above T3 = {T3_limit} K (code compressor_discharge_hot). Stall and surge are not simulated by the steady model.
