"""Operating cost and CO2 at Engineer depth (SPEC 14.7.1).

Fuel flow from the model, the sourced jet fuel price (adjustable, with its source and
date) and the sourced CO2 factor give the cost and emissions per hour, per kN of thrust
per hour and per trip. The cost per unit thrust is TSFC times the price of a kilogram of
fuel, which is how a lower TSFC turns directly into a lower operating cost.
"""

import streamlit as st

from realworld import data
from ui import controls, units

SECONDS_PER_HOUR = 3600.0
TRIP_HOURS = (0.5, 15.0)  # h, the trip-length input's range


def price_per_kg(price_per_gallon):
    """Fuel price per kilogram [US$/kg]: price per gallon / (litres per gallon x density in kg/L)."""
    return price_per_gallon / (data.value("us_gallon") * data.value("jet_a_density") / 1000.0)


def cost_per_kN_hour(tsfc_kg_per_N_h, price_per_gallon):
    """Fuel cost per kN of thrust per hour [US$/(kN h)] = TSFC [kg/(N h)] x 1000 N/kN x price [US$/kg]."""
    return tsfc_kg_per_N_h * 1000.0 * price_per_kg(price_per_gallon)


def render_engineer_costs(result):
    """Draw the Free Play operating-cost section for a steady operating point."""
    if result is None or result.performance.thrust <= 0.0:
        return
    st.subheader("Operating cost and CO\u2082")
    controls.fuel_price()
    left, right = st.columns(2)
    price = left.number_input("Jet fuel price [US$/US gal]", min_value=controls.FUEL_PRICE_RANGE[0],
                              max_value=controls.FUEL_PRICE_RANGE[1], step=0.05, format="%.2f",
                              key=controls.FUEL_PRICE_KEY, help=data.citation("jet_fuel_price"))
    hours = right.number_input("Trip length [h]", min_value=TRIP_HOURS[0], max_value=TRIP_HOURS[1], value=2.0,
                               step=0.5, key="engineer_trip_hours")
    m_dot_f = result.m_dot_f
    tsfc = result.performance.tsfc_kg_per_N_h
    columns = st.columns(4)
    columns[0].metric("Fuel cost", f"US$ {units.fuel_cost_per_hour(m_dot_f, price):,.0f}/h")
    columns[1].metric("Cost per kN of thrust", f"US$ {cost_per_kN_hour(tsfc, price):,.2f}",
                      help="Fuel cost per kN of thrust per hour [US$/(kN h)] = TSFC [kg/(N h)] x 1000 N/kN x fuel "
                           "price per kg")
    columns[2].metric("CO\u2082", f"{units.co2_kg_per_hour(m_dot_f):,.0f} kg/h", help=data.citation("co2_per_kg_fuel"))
    columns[3].metric(f"Trip ({hours:g} h)", f"US$ {units.fuel_cost_per_hour(m_dot_f, price) * hours:,.0f}",
                      f"{m_dot_f * SECONDS_PER_HOUR * hours:,.0f} kg fuel, "
                      f"{units.co2_kg_per_hour(m_dot_f) * hours:,.0f} kg CO\u2082", delta_color="off")
    st.caption(f"Cost per unit thrust = TSFC x fuel price per kg (US$ {price_per_kg(price):.2f}/kg at this price), so "
               "every percent of TSFC saved is a percent of fuel cost saved at the same thrust. Fuel price default: "
               + data.citation("jet_fuel_price"))
