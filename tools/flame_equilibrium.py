"""Chemical-equilibrium adiabatic flame temperatures for the Combustor Lab (SPEC 16.2.1).

Offline tool. It is not imported by the app: it computes the table in
realworld/flame_table.json, which the app
interpolates through realworld/flame_table.py. Run it again with
    python tools/flame_equilibrium.py
to regenerate that file (about twenty seconds).

Method (Gordon and McBride's free-energy minimization, as in NASA's CEA program):
    For a fixed temperature T and pressure P, the composition of the burned gas
    minimizes the Gibbs free energy subject to conservation of each element. With
    ideal-gas species j, the condition is mu_j/RT = sum_k pi_k*a_kj, where
        mu_j/RT = h_j/(R*T) - s_j/R + ln(n_j/n) + ln(P/P_ref)
    and a_kj is the number of atoms of element k in species j. The Newton
    iteration and its damping follow Gordon & McBride (1994), NASA RP-1311, Part I,
    sections 2.3-2.5 and 3.3. For a fixed enthalpy (adiabatic, constant pressure)
    the temperature is varied until the products' enthalpy equals the reactants'.

Data:
    Species properties are NASA 7-coefficient polynomials from McBride, Gordon and
    Reno (1993), "Coefficients for Calculating Thermodynamic and Transport
    Properties of Individual Species", NASA TM-4513 (NASA Glenn database), as
    distributed in Cantera's nasa_gas.yaml; the comment after each species is the
    data note from that report. The standard state is 1 bar.
    Jet A is the fuel of NASA TP-2359 (Jones, Trout, Wear and McBride, 1984,
    "Combustion Gas Properties I - ASTM Jet A Fuel and Dry Air"): liquid CH1.9067
    at 298.15 K with an enthalpy of formation of -5059.80 cal/mol, which gives the
    report's lower heat of combustion of 18,600 Btu/lb.
    Dry air is CEA's "Air": 78.0840 % N2, 20.9476 % O2, 0.9365 % Ar and 0.0319 %
    CO2 by mole (as listed by Marzouk, 2023, Eng. Technol. Appl. Sci. Res. 13(4),
    11437-11444).

Validation (tests/test_flame_temperature.py):
    NASA TP-2359 equilibrium temperatures for Jet A and dry air, and Marzouk's
    (2023) CEARUN values for stoichiometric methane-air and hydrogen-air at
    298.15 K and 1 atm (equilibrium and complete combustion).
"""

import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

R_UNIVERSAL = 8.314462618  # J/(mol*K)
P_REF_ATM = 1.0e5 / 101325.0  # atm, the 1 bar standard state of the polynomials
CAL = 4.184  # J per thermochemical calorie (NASA's convention)
ELEMENTS = ("C", "H", "O", "N", "Ar")
ATOMIC_MASS = {"C": 12.0107, "H": 1.00794, "O": 15.9994, "N": 14.0067, "Ar": 39.948}  # g/mol

# name: (composition, (T_low, T_mid, T_high) [K], low-range a1..a7, high-range a1..a7)
SPECIES = {
    'Ar': ({'Ar': 1}, (200.0, 6000.0, 6000.0), (2.5, 0.0, 0.0, 0.0, 0.0, -745.375, 4.37967491), (2.5, 0.0, 0.0, 0.0, 0.0, -745.375, 4.37967491)),  # L 6/88
    'CO': ({'C': 1, 'O': 1}, (200.0, 1000.0, 6000.0), (3.57953347, -0.00061035368, 1.01681433e-06, 9.07005884e-10, -9.04424499e-13, -14344.086, 3.50840928), (3.04848583, 0.00135172818, -4.85794075e-07, 7.88536486e-11, -4.69807489e-15, -14266.1171, 6.0170979)),  # TPIS79
    'CO2': ({'C': 1, 'O': 2}, (200.0, 1000.0, 6000.0), (2.35677352, 0.00898459677, -7.12356269e-06, 2.45919022e-09, -1.43699548e-13, -48371.9697, 9.90105222), (4.63659493, 0.00274131991, -9.95828531e-07, 1.60373011e-10, -9.16103468e-15, -49024.9341, -1.93534855)),  # L 7/88
    'H': ({'H': 1}, (200.0, 1000.0, 6000.0), (2.5, 0.0, 0.0, 0.0, 0.0, 25473.6599, -0.446682853), (2.50000286, -5.65334214e-09, 3.63251723e-12, -9.1994972e-16, 7.95260746e-20, 25473.6589, -0.446698494)),  # L 5/93
    'H2': ({'H': 2}, (200.0, 1000.0, 6000.0), (2.34433112, 0.00798052075, -1.9478151e-05, 2.01572094e-08, -7.37611761e-12, -917.935173, 0.683010238), (2.93286579, 0.000826607967, -1.46402335e-07, 1.54100359e-11, -6.88804432e-16, -813.065597, -1.02432887)),  # TPIS78
    'H2O': ({'H': 2, 'O': 1}, (200.0, 1000.0, 6000.0), (4.19864056, -0.0020364341, 6.52040211e-06, -5.48797062e-09, 1.77197817e-12, -30293.7267, -0.849032208), (2.67703787, 0.00297318329, -7.7376969e-07, 9.44336689e-11, -4.26900959e-15, -29885.8938, 6.88255571)),  # L 8/89
    'HO2': ({'H': 1, 'O': 2}, (200.0, 1000.0, 6000.0), (4.30179801, -0.00474912051, 2.11582891e-05, -2.42763894e-08, 9.29225124e-12, 294.80804, 3.71666245), (4.17228728, 0.00188117647, -3.46277408e-07, 1.94657853e-11, 1.76254294e-16, 61.8102964, 2.95767746)),  # L 5/89
    'N': ({'N': 1}, (200.0, 1000.0, 6000.0), (2.5, 0.0, 0.0, 0.0, 0.0, 56104.6378, 4.19390932), (2.41594293, 0.0001748906, -1.19023667e-07, 3.02262387e-11, -2.0360979e-15, 56133.7748, 4.64960986)),  # L 6/88
    'NO': ({'N': 1, 'O': 1}, (200.0, 1000.0, 6000.0), (4.21859896, -0.00463988124, 1.10443049e-05, -9.34055507e-09, 2.80554874e-12, 9845.09964, 2.28061001), (3.26071234, 0.00119101135, -4.29122646e-07, 6.94481463e-11, -4.03295681e-15, 9921.43132, 6.36900518)),  # TPIS89
    'NO2': ({'N': 1, 'O': 2}, (200.0, 1000.0, 6000.0), (3.94403907, -0.00158547444, 1.66578984e-05, -2.04754478e-08, 7.83503265e-12, 2896.59865, 6.31196225), (4.88474429, 0.00217241639, -8.2807902e-07, 1.57477293e-10, -1.05110549e-14, 2316.48462, -0.117357075)),  # L 7/88
    'N2': ({'N': 2}, (200.0, 1000.0, 6000.0), (3.53100528, -0.000123660987, -5.02999437e-07, 2.43530612e-09, -1.40881235e-12, -1046.97628, 2.96747468), (2.95257626, 0.00139690057, -4.92631691e-07, 7.86010367e-11, -4.60755321e-15, -923.948645, 5.87189252)),  # TPIS78
    'O': ({'O': 1}, (200.0, 1000.0, 6000.0), (3.1682671, -0.00327931884, 6.64306396e-06, -6.12806624e-09, 2.11265971e-12, 29122.2592, 2.05193346), (2.54363697, -2.73162486e-05, -4.1902952e-09, 4.95481845e-12, -4.79553694e-16, 29226.012, 4.92229457)),  # L 1/90
    'OH': ({'O': 1, 'H': 1}, (200.0, 1000.0, 6000.0), (3.99201543, -0.00240131752, 4.61793841e-06, -3.88113333e-09, 1.3641147e-12, 3615.08056, -0.103925458), (2.83864607, 0.00110725586, -2.93914978e-07, 4.20524247e-11, -2.42169092e-15, 3943.95852, 5.84452662)),  # TPIS78
    'O2': ({'O': 2}, (200.0, 1000.0, 6000.0), (3.78245636, -0.00299673415, 9.847302e-06, -9.68129508e-09, 3.24372836e-12, -1063.94356, 3.65767573), (3.66096083, 0.000656365523, -1.41149485e-07, 2.05797658e-11, -1.29913248e-15, -1215.97725, 3.41536184)),  # TPIS89
    'CH4': ({'C': 1, 'H': 4}, (200.0, 1000.0, 6000.0), (5.14987613, -0.0136709788, 4.91800599e-05, -4.84743026e-08, 1.66693956e-11, -10246.6476, -4.64130376), (1.63552643, 0.0100842795, -3.36916254e-06, 5.34958667e-10, -3.15518833e-14, -10005.6455, 9.99313326)),  # L 8/88
}

PRODUCTS = ("Ar", "CO", "CO2", "H", "H2", "H2O", "HO2", "N", "NO", "NO2", "N2", "O", "OH", "O2")
COMPLETE_LEAN_PRODUCTS = ("Ar", "CO2", "H2O", "N2", "O2")  # complete combustion, no dissociation

AIR = {"N2": 0.780840, "O2": 0.209476, "Ar": 0.009365, "CO2": 0.000319}  # mole fractions (CEA "Air")
JET_A_H_PER_C = 1.9067  # NASA TP-2359
JET_A_HF_LIQUID = -5059.80 * CAL  # J/mol of CH1.9067, liquid at 298.15 K (NASA TP-2359)
FUEL_T = 298.15  # K, temperature of the liquid fuel (NASA TP-2359)

TABLE_PHI = (0.02, 0.04, 0.06, 0.08) + tuple(round(0.1 + 0.05 * i, 2) for i in range(39)) + (2.2, 2.4, 2.6, 2.8)
# 0.02 ... 2.80: idle exhaust is near 0.09 and the richest rich-sweep primary zone near 2.5.
# Gas-phase products only. Near phi = 2.95 the mixture has fewer O atoms than C atoms, so no gas-phase
# product set can hold the carbon (real mixtures form solid soot); the table stops at 2.8 (O/C = 1.05).
TABLE_T_AIR = tuple(200.0 + 50.0 * i for i in range(23))  # K, 200 ... 1300
TABLE_P_ATM = (0.1, 0.3, 1.0, 3.0, 10.0, 20.0, 35.0, 50.0)  # atm
TABLE_FILE = Path(__file__).resolve().parent.parent / "realworld" / "flame_table.json"


# --- Species properties ----------------------------------------------------------------------------


def _coefficients(name, T):
    """Return the NASA polynomial coefficients of a species valid at T."""
    _, (T_low, T_mid, T_high), low, high = SPECIES[name]
    return low if T < T_mid else high


def h_RT(name, T):
    """Return h/(R*T) of one species at T [K] (enthalpy includes formation)."""
    a = _coefficients(name, T)
    return a[0] + a[1] * T / 2 + a[2] * T**2 / 3 + a[3] * T**3 / 4 + a[4] * T**4 / 5 + a[5] / T


def s_R(name, T):
    """Return s/R of one species at T [K] and the 1 bar standard state."""
    a = _coefficients(name, T)
    return a[0] * math.log(T) + a[1] * T + a[2] * T**2 / 2 + a[3] * T**3 / 3 + a[4] * T**4 / 4 + a[6]


def molar_mass(name):
    """Return the molar mass of a species [g/mol]."""
    return sum(ATOMIC_MASS[element] * count for element, count in SPECIES[name][0].items())


# --- Reactants -------------------------------------------------------------------------------------

AIR_MOLAR_MASS = sum(x * molar_mass(name) for name, x in AIR.items())  # g/mol
JET_A_MOLAR_MASS = ATOMIC_MASS["C"] + JET_A_H_PER_C * ATOMIC_MASS["H"]  # g/mol of CH1.9067


def stoichiometric_far(fuel="jet_a"):
    """Return the stoichiometric fuel-air mass ratio [-] for complete combustion to CO2 and H2O."""
    carbon, hydrogen, molar = _fuel_formula(fuel)
    o2_per_fuel = carbon + hydrogen / 4.0  # mol O2 per mol fuel
    air_per_fuel = o2_per_fuel / AIR["O2"]  # mol air per mol fuel
    return molar / (air_per_fuel * AIR_MOLAR_MASS)


def _fuel_formula(fuel):
    """Return (C atoms, H atoms, molar mass [g/mol]) of one mole of fuel."""
    if fuel == "jet_a":
        return 1.0, JET_A_H_PER_C, JET_A_MOLAR_MASS
    composition = SPECIES[fuel][0]
    return float(composition.get("C", 0)), float(composition.get("H", 0)), molar_mass(fuel)


def reactants(fuel, phi, T_air):
    """Return (element moles b [mol per kg of air], reactant enthalpy [J per kg of air]).

    Jet A enters as liquid at 298.15 K (NASA TP-2359); a gaseous fuel (CH4, H2)
    enters at the air temperature.
    """
    carbon, hydrogen, molar = _fuel_formula(fuel)
    air_mol = 1000.0 / AIR_MOLAR_MASS  # mol of air per kg of air
    fuel_mol = phi * stoichiometric_far(fuel) * 1000.0 / molar  # mol fuel per kg of air
    b = dict.fromkeys(ELEMENTS, 0.0)
    enthalpy = 0.0
    for name, x in AIR.items():
        n = air_mol * x
        for element, count in SPECIES[name][0].items():
            b[element] += n * count
        enthalpy += n * h_RT(name, T_air) * R_UNIVERSAL * T_air
    b["C"] += fuel_mol * carbon
    b["H"] += fuel_mol * hydrogen
    if fuel == "jet_a":
        enthalpy += fuel_mol * JET_A_HF_LIQUID
    else:
        enthalpy += fuel_mol * h_RT(fuel, T_air) * R_UNIVERSAL * T_air
    return b, enthalpy


# --- Equilibrium -----------------------------------------------------------------------------------


class Mixture:
    """A set of gaseous product species for one element vector."""

    def __init__(self, b, species=PRODUCTS):
        self.elements = [element for element in ELEMENTS if b[element] > 0.0]
        self.names = [name for name in species if all(e in self.elements for e in SPECIES[name][0])]
        self.a = np.array([[SPECIES[name][0].get(e, 0) for name in self.names] for e in self.elements], float)
        self.b = np.array([b[e] for e in self.elements])
        self.ln_n = None

    def mu0_RT(self, T):
        """Standard chemical potential mu0/(R*T) of each species at T."""
        return np.array([h_RT(name, T) - s_R(name, T) for name in self.names])

    def enthalpy(self, T, ln_n):
        """Mixture enthalpy [J per kg of air] for mole numbers exp(ln_n)."""
        h = np.array([h_RT(name, T) for name in self.names]) * R_UNIVERSAL * T
        return float(np.exp(ln_n) @ h)

    def equilibrate_tp(self, T, P_atm):
        """Return ln(n_j) at chemical equilibrium for fixed T [K] and P [atm] (NASA RP-1311 method).

        Starts from the previous answer; if that fails to converge, starts again from
        CEA's uniform initial estimate, and finally accepts a looser tolerance.
        """
        try:
            return self._iterate(T, P_atm, 500, 0.5e-7)
        except RuntimeError:
            self.ln_n = None
        try:
            return self._iterate(T, P_atm, 3000, 0.5e-7)
        except RuntimeError:
            self.ln_n = None
        return self._iterate(T, P_atm, 3000, 0.5e-5)  # CEA's own convergence tolerance

    def _iterate(self, T, P_atm, max_iter, tolerance):
        """One Newton solve of the equilibrium equations; raises RuntimeError if it does not converge."""
        species_count = len(self.names)
        if self.ln_n is None:
            n_total = 0.1 * self.b.sum()
            ln_n = np.full(species_count, math.log(n_total / species_count))
        else:
            ln_n = self.ln_n.copy()
            n_total = float(np.exp(ln_n).sum())
        ln_n_total = math.log(n_total)
        mu0 = self.mu0_RT(T)
        ln_p = math.log(P_atm / P_REF_ATM)
        elements = len(self.elements)
        for _ in range(max_iter):
            n = np.exp(ln_n)
            mu = mu0 + ln_n - ln_n_total + ln_p  # mu_j/RT
            weighted = self.a * n  # a_kj*n_j
            matrix = np.zeros((elements + 1, elements + 1))
            matrix[:elements, :elements] = weighted @ self.a.T
            matrix[:elements, elements] = weighted.sum(axis=1)
            matrix[elements, :elements] = weighted.sum(axis=1)
            matrix[elements, elements] = n.sum() - n_total
            rhs = np.empty(elements + 1)
            rhs[:elements] = self.b - weighted.sum(axis=1) + weighted @ mu
            rhs[elements] = n_total - n.sum() + n @ mu
            try:
                solution = np.linalg.solve(matrix, rhs)
            except np.linalg.LinAlgError:  # a species set that has all but vanished (far from the answer)
                solution = np.linalg.lstsq(matrix, rhs, rcond=None)[0]
            pi, d_ln_total = solution[:elements], solution[elements]
            d_ln_n = -mu + self.a.T @ pi + d_ln_total
            # Damping (RP-1311 eqs. 3.1-3.3)
            relative = ln_n - ln_n_total
            major = relative > -18.420681
            big = max(5.0 * abs(d_ln_total), np.max(np.abs(d_ln_n[major]), initial=0.0))
            lam1 = 2.0 / big if big > 2.0 else 1.0
            minor = (~major) & (d_ln_n >= 0.0)
            lam2 = 1.0
            if np.any(minor):
                denominator = d_ln_n[minor] - d_ln_total
                with np.errstate(divide="ignore", invalid="ignore"):
                    ratios = np.abs((-relative[minor] - 9.2103404) / denominator)
                ratios = ratios[np.isfinite(ratios)]
                if ratios.size:
                    lam2 = float(ratios.min())
            lam = min(1.0, lam1, lam2)
            ln_n_total = ln_n_total + lam * d_ln_total
            # Keep trace species above a mole fraction of e^-150 (about 1e-65) so no row of the matrix vanishes
            ln_n = np.maximum(ln_n + lam * d_ln_n, ln_n_total - 150.0)
            n_total = math.exp(ln_n_total)
            n = np.exp(ln_n)
            if (np.max(n * np.abs(d_ln_n)) / n.sum() < tolerance
                    and n_total * abs(d_ln_total) / n.sum() < tolerance):
                self.ln_n = ln_n
                return ln_n
        raise RuntimeError(f"equilibrium did not converge at T = {T} K, P = {P_atm} atm")


def adiabatic_flame_temperature(phi, T_air, P_atm, fuel="jet_a", mode="equilibrium"):
    """Return the constant-pressure adiabatic flame temperature [K].

    Inputs:
        phi: equivalence ratio [-], (f/a)/(f/a)_stoich.
        T_air: air temperature [K] (Jet A enters as liquid at 298.15 K).
        P_atm: pressure [atm].
        fuel: "jet_a", "CH4" or "H2".
        mode: "equilibrium" (all 14 product species, so dissociation is included) or
            "complete" (lean or stoichiometric only: products CO2, H2O, O2, N2, Ar).
    """
    b, h_reactants = reactants(fuel, phi, T_air)
    if mode == "complete":
        if phi > 1.0 + 1e-12:
            raise ValueError("complete combustion is defined here for phi <= 1 only")
        mix = Mixture(b, COMPLETE_LEAN_PRODUCTS)
        n = _complete_products(mix, b)
        ln_n = np.log(np.maximum(n, 1e-300))
        return brentq(lambda T: mix.enthalpy(T, ln_n) - h_reactants, 200.0, 6000.0, xtol=1e-7)
    mix = Mixture(b)

    def residual(T):
        return mix.enthalpy(T, mix.equilibrate_tp(T, P_atm)) - h_reactants

    T_low = max(200.0, T_air)
    # Upper bracket: no Jet A-air flame from up to 1300 K air at up to 50 atm reaches 3400 K
    return brentq(residual, T_low, 3600.0, xtol=1e-6)


def _complete_products(mix, b):
    """Mole numbers of CO2, H2O, N2, Ar and the excess O2 for complete lean combustion."""
    n = dict.fromkeys(mix.names, 0.0)
    n["CO2"] = b["C"]
    n["H2O"] = b["H"] / 2.0
    n["N2"] = b["N"] / 2.0
    n["Ar"] = b["Ar"]
    n["O2"] = (b["O"] - 2.0 * n["CO2"] - n["H2O"]) / 2.0
    return np.array([n[name] for name in mix.names])


# --- The table -------------------------------------------------------------------------------------


def build_table():
    """Return the equilibrium flame-temperature table [K], indexed [phi][T_air][P]."""
    table = []
    for phi in TABLE_PHI:
        rows = []
        for T_air in TABLE_T_AIR:
            rows.append(tuple(round(adiabatic_flame_temperature(phi, T_air, P), 1) for P in TABLE_P_ATM))
        table.append(tuple(rows))
        print(f"phi = {phi:.2f} done")
    return tuple(table)


def write_table(table, path=TABLE_FILE):
    """Write realworld/flame_table.json: the axes, the table and where it came from."""
    document = {
        "description": ("Equilibrium (constant-pressure, adiabatic) flame temperature of NASA TP-2359 Jet A "
                        "(liquid CH1.9067 at 298.15 K) in dry air, from NASA TM-4513 data with the NASA "
                        "RP-1311 method. Generated by tools/flame_equilibrium.py; do not edit by hand."),
        "units": {"phi": "-", "T_air": "K", "P_atm": "atm", "T": "K"},
        "F_ST": stoichiometric_far(),
        "phi": list(TABLE_PHI),
        "T_air": list(TABLE_T_AIR),
        "P_atm": list(TABLE_P_ATM),
        "T": [[list(row) for row in rows] for rows in table],
    }
    path.write_text(json.dumps(document, separators=(",", ":")) + chr(10), encoding="ascii", newline=chr(10))


if __name__ == "__main__":
    write_table(build_table())
    print(f"wrote {TABLE_FILE}")
