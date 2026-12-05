import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from datetime import date

st.set_page_config(page_title="NutriScan", page_icon="🥗", layout="wide")

DATA_FILE = Path(__file__).parent / "nutrition_data.csv"
COLUMNS = ["food", "calories", "protein", "carbs", "fat", "fiber"]

def load_food_database():
    if not DATA_FILE.exists():
        return pd.DataFrame(columns=COLUMNS)
    df = pd.read_csv(DATA_FILE)
    for col in COLUMNS:
        if col not in df.columns:
            df[col] = 0
    df["food"] = df["food"].astype(str).str.strip().str.lower()
    return df[COLUMNS]

def save_food_database(df):
    df.to_csv(DATA_FILE, index=False)

def calculate_nutrients(food_row, quantity_grams):
    """Food database values are per 100 g."""
    factor = quantity_grams / 100
    return {
        "calories": float(food_row["calories"]) * factor,
        "protein": float(food_row["protein"]) * factor,
        "carbs": float(food_row["carbs"]) * factor,
        "fat": float(food_row["fat"]) * factor,
        "fiber": float(food_row["fiber"]) * factor,
    }

def make_daily_summary(log_df):
    if log_df.empty:
        return {name: 0.0 for name in COLUMNS[1:]}
    return {
        name: float(log_df[name].sum())
        for name in COLUMNS[1:]
    }

st.title("🥗 NutriScan")
st.caption("A nutrition intake tracker and analyzer — educational estimates, not a medical diagnosis.")

food_db = load_food_database()

if "food_log" not in st.session_state:
    st.session_state.food_log = pd.DataFrame(
        columns=["date", "food", "quantity_g", "calories", "protein", "carbs", "fat", "fiber"]
    )

with st.sidebar:
    st.header("Settings")
    selected_date = st.date_input("Diary date", value=date.today())
    st.caption("Reference targets are optional. Enter values only from a reliable source or your project supervisor.")
    st.subheader("Optional reference values")
    targets = {
        "calories": st.number_input("Calories (kcal)", min_value=0.0, value=0.0, step=50.0),
        "protein": st.number_input("Protein (g)", min_value=0.0, value=0.0, step=5.0),
        "carbs": st.number_input("Carbohydrates (g)", min_value=0.0, value=0.0, step=5.0),
        "fat": st.number_input("Fat (g)", min_value=0.0, value=0.0, step=5.0),
        "fiber": st.number_input("Fiber (g)", min_value=0.0, value=0.0, step=2.0),
    }

tab_log, tab_report, tab_database, tab_about = st.tabs(
    ["Food diary", "Daily report", "Food database", "About"]
)

with tab_log:
    st.subheader("Add food to your diary")
    if food_db.empty:
        st.warning("The food database is empty. Add foods in the Food database tab first.")
    else:
        food_options = sorted(food_db["food"].dropna().unique().tolist())
        with st.form("food_entry_form"):
            chosen_food = st.selectbox("Choose a food", food_options)
            quantity = st.number_input("Quantity (grams)", min_value=1.0, value=100.0, step=10.0)
            submitted = st.form_submit_button("Add to diary")
        if submitted:
            row = food_db.loc[food_db["food"] == chosen_food].iloc[0]
            nutrients = calculate_nutrients(row, quantity)
            entry = {
                "date": str(selected_date),
                "food": chosen_food,
                "quantity_g": quantity,
                **nutrients
            }
            st.session_state.food_log = pd.concat(
                [st.session_state.food_log, pd.DataFrame([entry])],
                ignore_index=True
            )
            st.success(f"Added {quantity:g} g of {chosen_food}.")

    todays_log = st.session_state.food_log[
        st.session_state.food_log["date"] == str(selected_date)
    ].copy()
    st.subheader("Foods recorded")
    if todays_log.empty:
        st.info("No foods recorded for this date yet.")
    else:
        st.dataframe(todays_log, use_container_width=True, hide_index=True)
        if st.button("Clear this day's entries"):
            st.session_state.food_log = st.session_state.food_log[
                st.session_state.food_log["date"] != str(selected_date)
            ].reset_index(drop=True)
            st.rerun()

with tab_report:
    st.subheader(f"Nutrition summary — {selected_date}")
    todays_log = st.session_state.food_log[
        st.session_state.food_log["date"] == str(selected_date)
    ].copy()
    totals = make_daily_summary(todays_log)

    metric_cols = st.columns(5)
    display_items = [
        ("Calories", "calories", "kcal"),
        ("Protein", "protein", "g"),
        ("Carbs", "carbs", "g"),
        ("Fat", "fat", "g"),
        ("Fiber", "fiber", "g"),
    ]
    for col, (label, key, unit) in zip(metric_cols, display_items):
        col.metric(label, f"{totals[key]:.1f} {unit}")

    if not todays_log.empty:
        chart_data = pd.DataFrame({
            "Nutrient": ["Protein", "Carbs", "Fat", "Fiber"],
            "Grams": [totals["protein"], totals["carbs"], totals["fat"], totals["fiber"]]
        }).set_index("Nutrient")
        st.subheader("Nutrient totals")
        st.bar_chart(chart_data)

        st.subheader("Food contribution")
        by_food = todays_log.groupby("food", as_index=False)["calories"].sum()
        st.bar_chart(by_food.set_index("food"))
    else:
        st.info("Add foods in the Food diary tab to create a report.")

    st.subheader("Comparison with entered reference values")
    st.caption("These comparisons are informational only. A logged day may be incomplete, and values depend on database accuracy.")
    for label, key, unit in display_items:
        target = targets[key]
        if target > 0:
            percent = totals[key] / target * 100
            st.write(f"**{label}:** {totals[key]:.1f} / {target:.1f} {unit} ({percent:.0f}%)")
            if totals[key] < target:
                st.warning(f"Recorded {label.lower()} is below the reference value you entered. This is not evidence of a deficiency.")
            else:
                st.success(f"Recorded {label.lower()} has reached the reference value you entered.")
        else:
            st.write(f"**{label}:** No reference value entered.")

    if not todays_log.empty:
        csv_bytes = todays_log.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download this day's report (CSV)",
            data=csv_bytes,
            file_name=f"nutriscan_{selected_date}.csv",
            mime="text/csv"
        )

with tab_database:
    st.subheader("Food composition database")
    st.caption("Sample values are illustrative and may vary by food variety, preparation, and source. Verify values before using them in a formal project.")
    st.dataframe(food_db, use_container_width=True, hide_index=True)

    st.markdown("#### Add a food")
    with st.form("add_food_form"):
        new_food = st.text_input("Food name").strip().lower()
        c1, c2, c3 = st.columns(3)
        new_calories = c1.number_input("Calories per 100 g", min_value=0.0, value=0.0)
        new_protein = c2.number_input("Protein (g per 100 g)", min_value=0.0, value=0.0)
        new_carbs = c3.number_input("Carbs (g per 100 g)", min_value=0.0, value=0.0)
        c4, c5 = st.columns(2)
        new_fat = c4.number_input("Fat (g per 100 g)", min_value=0.0, value=0.0)
        new_fiber = c5.number_input("Fiber (g per 100 g)", min_value=0.0, value=0.0)
        add_submitted = st.form_submit_button("Save food")
    if add_submitted:
        if not new_food:
            st.error("Enter a food name.")
        elif new_food in food_db["food"].values:
            st.error("That food is already in the database.")
        else:
            new_row = pd.DataFrame([{
                "food": new_food,
                "calories": new_calories,
                "protein": new_protein,
                "carbs": new_carbs,
                "fat": new_fat,
                "fiber": new_fiber
            }])
            food_db = pd.concat([food_db, new_row], ignore_index=True)
            save_food_database(food_db)
            st.success(f"Saved {new_food} to the database.")
            st.rerun()

with tab_about:
    st.subheader("What NutriScan does")
    st.markdown("""
    - Records foods and their quantities.
    - Estimates nutrient intake using values stored per 100 g.
    - Summarizes daily calories, protein, carbohydrates, fat, and fiber.
    - Compares recorded totals with reference values entered by the user.
    - Displays charts and allows CSV report export.

    **Limitations:** Results depend on the accuracy of the food database and the quantities entered. This tool does not diagnose nutrient deficiencies, assess medical conditions, or replace advice from a qualified health professional.
    """)
    st.info("This is the first complete core version. An AI explanation feature can be added later using a securely stored API key; calculations should continue to come from the database and Python functions, not from AI guesses.")
