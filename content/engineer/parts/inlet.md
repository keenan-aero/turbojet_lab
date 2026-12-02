<!-- Engineer part page: the diffuser (SPEC 15.3). -->

## summary
Diffuser, stations 0 -> 2: adiabatic deceleration to negligible velocity (ram compression in flight).

## notes
Stagnation temperature is conserved, so T2 depends only on V0; the diffuser efficiency eta_d sets how much of the ideal ram pressure rise is recovered. At V0 = 0 the diffuser does nothing (T2 = T0, P2 = P0) and generates no entropy, so the what-if below has no effect on a static test. Try a flight speed in the sidebar.

## limits
The model sets no limit on the diffuser. Real inlets limit the flow distortion delivered to the compressor and must keep a stable shock system at supersonic speeds; neither is modeled.

## key_idea
Ram compression is free pressure: the diffuser turns flight kinetic energy into pressure ahead of the compressor.

## meaning
In flight the diffuser converts the incoming air's kinetic energy into pressure before the compressor sees it: at V0 = {V0} m/s it delivers P2 = {P2} kPa from P0 = {P0} kPa. Every kilopascal it recovers is pressure the compressor does not have to make, so a good diffuser raises the whole cycle's pressure ratio for free, and a lossy one (lower eta_d) gives part of the ram rise away. In a static test (V0 = 0) the diffuser does nothing: T2 = T0 and P2 = P0.

## build
The inlet duct and its lip are usually aluminium alloy or composite panels, shaped for smooth flow at every flight speed and angle. The lip is often heated with hot bleed air or electrically to keep ice from forming.
