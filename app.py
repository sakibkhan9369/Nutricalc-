import streamlit as st
import pandas as pd
from pathlib import Path
from datetime import date

st.set_page_config(page_title="NutriScan", page_icon="🥗", layout="wide")
BASE = Path(__file__).parent
FOOD_FILE = BASE / "nutrition_data.csv"
REF_FILE = BASE / "reference_data.csv"

def load_csv(path):
    return pd.read_csv(path) if path.exists() else pd.DataFrame()

def calculate(row, grams):
    factor = grams / 100
    return {n: float(row[n]) * factor for n in ["calories", "protein", "carbs", "fat", "fiber"]}

def totals(log):
    return {n: float(pd.to_numeric(log[n], errors="coerce").fillna(0).sum()) if not log.empty else 0.0
            for n in ["calories", "protein", "carbs", "fat", "fiber"]}

food_db = load_csv(FOOD_FILE)
refs = load_csv(REF_FILE)
if "food_log" not in st.session_state:
    st.session_state.food_log = pd.DataFrame(columns=["date","food","quantity_g","calories","protein","carbs","fat","fiber"])

st.title("🥗 NutriScan")
st.caption("Nutrition intake tracker and educational analyzer — not a medical diagnosis.")

with st.sidebar:
    st.header("Profile for comparison")
    age_group = st.selectbox("Age group", ["10–12 years", "13–15 years", "16–18 years"])
    category = st.selectbox("ICMR–NIN reference category", ["Boys", "Girls"])
    selected_date = st.date_input("Diary date", value=date.today())

diary, comparison, database, about = st.tabs(["Food diary", "Nutrition comparison", "Food database", "About"])

with diary:
    st.subheader("Add food")
    if food_db.empty:
        st.error("Food database is missing.")
    else:
        food_db["food"] = food_db["food"].astype(str).str.strip().str.lower()
        with st.form("food_entry"):
            food = st.selectbox("Food", sorted(food_db["food"].dropna().unique()))
            grams = st.number_input("Quantity (grams)", min_value=1.0, value=100.0, step=10.0)
            submitted = st.form_submit_button("Add to diary")
        if submitted:
            row = food_db.loc[food_db["food"] == food].iloc[0]
            entry = {"date": str(selected_date), "food": food, "quantity_g": grams, **calculate(row, grams)}
            st.session_state.food_log = pd.concat([st.session_state.food_log, pd.DataFrame([entry])], ignore_index=True)
            st.success(f"Added {grams:g} g of {food}.")
    today = st.session_state.food_log[st.session_state.food_log["date"] == str(selected_date)].copy()
    st.subheader("Foods recorded")
    if today.empty:
        st.info("No foods recorded for this date.")
    else:
        st.dataframe(today, use_container_width=True, hide_index=True)
        if st.button("Clear this day's entries"):
            st.session_state.food_log = st.session_state.food_log[st.session_state.food_log["date"] != str(selected_date)]
            st.rerun()

with comparison:
    st.subheader("Age-based nutrition comparison")
    st.write(f"**Selected reference:** {category}, {age_group}")
    today = st.session_state.food_log[st.session_state.food_log["date"] == str(selected_date)].copy()
    consumed = totals(today)
    ref = refs[(refs["age_group"] == age_group) & (refs["category"] == category)]
    if ref.empty:
        st.error("No matching reference row found.")
    else:
        ref = ref.iloc[0]
        st.caption("Reference source: ICMR–NIN RDA 2020 summary, reproduced in FSSAI's direction dated 2 August 2021.")
        st.info("This first version compares protein and dietary fibre only. Other nutrient values are not yet available in the food database.")
        for label, key, unit, kind in [
            ("Protein", "protein", "g/day", "RDA"),
            ("Dietary fibre", "fiber", "g/day", "AI")
        ]:
            target = float(ref[key])
            amount = consumed[key]
            pct = amount / target * 100 if target else 0
            st.markdown(f"**{label} ({kind})**")
            st.write(f"Recorded: {amount:.1f} {unit}  |  Reference: {target:.1f} {unit}")
            st.progress(min(pct / 100, 1.0))
            st.write(f"{pct:.0f}% of reference value")
            st.divider()
        with st.expander("Why aren't other nutrients compared yet?"):
            st.write("The current food database has no verified calcium, iron, zinc or vitamin values. NutriScan will not invent missing nutrient data. Those comparisons can be enabled after reliable composition data is added.")
        st.warning("A single day's food log cannot diagnose a deficiency or establish long-term dietary adequacy. The result depends on complete food logging and accurate food data. Fibre is labelled Adequate Intake (AI), not RDA, in the source table.")

with database:
    st.subheader("Food composition database")
    st.caption("Starter values per 100 g; verify them against reliable food-composition sources.")
    st.dataframe(food_db, use_container_width=True, hide_index=True)
    st.markdown("#### Add a food")
    with st.form("add_food"):
        name = st.text_input("Food name").strip().lower()
        a,b,c = st.columns(3)
        kcal = a.number_input("Calories per 100 g", min_value=0.0)
        protein = b.number_input("Protein (g)", min_value=0.0)
        carbs = c.number_input("Carbohydrates (g)", min_value=0.0)
        d,e = st.columns(2)
        fat = d.number_input("Fat (g)", min_value=0.0)
        fiber = e.number_input("Fibre (g)", min_value=0.0)
        save = st.form_submit_button("Save food")
    if save:
        if not name:
            st.error("Enter a food name.")
        elif name in food_db["food"].astype(str).str.lower().values:
            st.error("Food already exists.")
        else:
            updated = pd.concat([food_db, pd.DataFrame([{"food":name,"calories":kcal,"protein":protein,"carbs":carbs,"fat":fat,"fiber":fiber}])], ignore_index=True)
            updated.to_csv(FOOD_FILE, index=False)
            st.success("Saved in the app's file. Hosted file changes may not persist after a restart.")
            st.rerun()

with about:
    st.subheader("About NutriScan")
    st.write("NutriScan records food intake and compares selected nutrients with age-group reference values. This version supports adolescent bands 10–12, 13–15 and 16–18 years.")
    st.write("It is an educational project, not a medical tool. It does not diagnose deficiencies or prescribe diets.")
    st.link_button("Open official ICMR–NIN 2020 reference table (FSSAI-hosted PDF)", "https://www.fssai.gov.in/upload/advisories/2021/08/6109077a384adDirection_RDA_02_08_2021.pdf")
