import streamlit as st
import plotly.express as px
from snowflake_utils import get_snowflake_session, load_data, predict_rent, get_rent_explanation

# ---------------- Snowflake Session ----------------
session = get_snowflake_session()
df = load_data(session)

# ---------------- Streamlit UI ----------------
st.set_page_config(page_title="NoBroker AI Rent Predictor", layout="wide")
st.title("🏠 NoBroker AI Rent Prediction")

# --- Property Input on Main Page ---
st.subheader("Enter Property Details")
col1, col2, col3 = st.columns(3)

with col1:
    location = st.text_input("Location (City/Area)", "Mumbai")
    bhk = st.number_input("BHK", min_value=1, max_value=10, value=1, step=1)
with col2:
    area = st.number_input("Area (sq ft)", min_value=0, max_value=10000, value=400, step=10)
    baths = st.number_input("Bathrooms", min_value=1, max_value=10, value=2, step=1)
with col3:
    balcony = st.selectbox("Balcony", ["Yes", "No"])
    balcony_flag = 1 if balcony == "Yes" else 0

# --- Predict Rent ---
if st.button("🔮 Predict Rent"):
    rent = predict_rent(session, location, bhk, area, baths, balcony_flag)
    if rent:
        st.success(f"Predicted Rent: ₹{rent:,.0f}")
        explanation = get_rent_explanation(session, location, bhk, area, baths, balcony_flag, rent)
        st.info(explanation)
    else:
        st.error("No matching properties found in database for given details.")

# --- Small Avg Rent Chart ---
st.markdown("### Average Rent by Location")
avg_df = df.groupby("LOCATION")["PRICE_NUM"].mean().reset_index()
fig = px.bar(avg_df, x="LOCATION", y="PRICE_NUM", title="Avg Rent per Location", height=300)
st.plotly_chart(fig, use_container_width=False)
