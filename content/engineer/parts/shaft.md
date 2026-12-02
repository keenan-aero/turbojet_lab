<!-- Engineer part page: the shaft (SPEC 15.3). -->

## summary
Shaft: carries the turbine work to the compressor with mechanical efficiency eta_m.

## notes
With eta_m = 1 (the default) every kilowatt of turbine power reaches the compressor. Below 1 the turbine must supply w_c/eta_m; the difference leaves the engine as the shaft loss in the energy balance.

## limits
The model sets no limit on the shaft. Rotor speed, bearings and lubrication are not modeled.

## key_idea
The shaft balance w_t eta_m = w_c ties the turbine to the compressor.

## meaning
The shaft only carries power: W_t = {W_t} kW from the turbine to the compressor, which uses W_c = {W_c} kW. Its mechanical efficiency eta_m = {eta_m} is the share that arrives; the rest, {W_loss} kW, is lost in the bearings. A lossier shaft makes the turbine take more energy from the gas, which lowers T5 and the thrust.

## build
Shafts are high-strength steel or nickel alloy, hollow to save weight, and run in ball and roller bearings fed with oil. The engine's oil system cools and lubricates the bearings and is monitored for pressure, temperature and metal particles.
