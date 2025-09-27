from snowflake.snowpark import Session
import streamlit as st

# ---------------- Snowflake session (cached, no repeated logins) ----------------
@st.cache_resource
def get_snowflake_session():
    conn_params = {
        "account": "XQEFMFM-HAKKODAINC_PARTNER",
        "user": "HARSHIT_TRIPATHI@HAKKODA.IO",
        "role": "PUBLIC",
        "warehouse": "COMPUTE_WH",
        "database": "HARSHIT_TRIPATHI_AI",
        "schema": "ASSIGNMENT_4",
        "authenticator": "externalbrowser"
    }
    return Session.builder.configs(conn_params).create()

# ---------------- Load and preprocess property data ----------------
def load_data(session):
    sql = """
        SELECT *,
            CASE
                WHEN PRICE ILIKE '%Cr%' THEN TRY_TO_NUMBER(REGEXP_REPLACE(PRICE, '[^0-9.]', '')) * 10000000
                WHEN PRICE ILIKE '%L%'  THEN TRY_TO_NUMBER(REGEXP_REPLACE(PRICE, '[^0-9.]', '')) * 100000
                ELSE TRY_TO_NUMBER(REGEXP_REPLACE(PRICE, '[^0-9.]', ''))
            END AS PRICE_NUM
        FROM PROPERTIES_DATA
    """
    return session.sql(sql).to_pandas()

# ---------------- Predict rent (derive from house price) ----------------
def predict_rent(session, location, bhk, area, baths, balcony_flag):
    # --- Global avg price per sqft ---
    global_sql = """
        SELECT AVG(
            CASE
                WHEN PRICE ILIKE '%Cr%' THEN TRY_TO_NUMBER(REGEXP_REPLACE(PRICE, '[^0-9.]', '')) * 10000000
                WHEN PRICE ILIKE '%L%'  THEN TRY_TO_NUMBER(REGEXP_REPLACE(PRICE, '[^0-9.]', '')) * 100000
                ELSE TRY_TO_NUMBER(REGEXP_REPLACE(PRICE, '[^0-9.]', ''))
            END / NULLIF(TOTAL_AREA,0)
        ) AS GLOBAL_AVG_PSQFT
        FROM PROPERTIES_DATA
        WHERE TOTAL_AREA IS NOT NULL
    """
    global_avg = session.sql(global_sql).collect()[0]["GLOBAL_AVG_PSQFT"]
    global_avg = float(global_avg)

    # --- Location avg price per sqft ---
    loc_sql = f"""
        SELECT AVG(
            CASE
                WHEN PRICE ILIKE '%Cr%' THEN TRY_TO_NUMBER(REGEXP_REPLACE(PRICE, '[^0-9.]', '')) * 10000000
                WHEN PRICE ILIKE '%L%'  THEN TRY_TO_NUMBER(REGEXP_REPLACE(PRICE, '[^0-9.]', '')) * 100000
                ELSE TRY_TO_NUMBER(REGEXP_REPLACE(PRICE, '[^0-9.]', ''))
            END / NULLIF(TOTAL_AREA,0)
        ) AS LOC_AVG_PSQFT
        FROM PROPERTIES_DATA
        WHERE LOCATION ILIKE '%{location}%'
          AND TOTAL_AREA IS NOT NULL
    """
    loc_result = session.sql(loc_sql).collect()
    loc_avg = loc_result[0]["LOC_AVG_PSQFT"]

    # Fallback if no location data → use global
    if loc_avg is None:
        loc_avg = global_avg

    loc_avg = float(loc_avg)

    # --- Location premium (dynamic vs global) ---
    location_factor = loc_avg / global_avg  

    # --- Base price (area + BHK baseline) ---
    estimated_price = loc_avg * area
    bhk_baseline = bhk * (global_avg * 200)  # each BHK gets a minimum baseline
    estimated_price += bhk_baseline

    # --- Convert to rent (3% yield ÷ 12 months) ---
    base_rent = estimated_price * 0.03 / 12

    # --- Adjustments ---
    adjustment = 1.0

    # Bathrooms: +5% each extra
    if baths > 1:
        adjustment *= 1 + (baths - 1) * 0.05

    # Balcony: +5%
    if balcony_flag == 1:
        adjustment *= 1.05

    # --- Final rent ---
    approx_rent = base_rent * location_factor * adjustment
    return round(approx_rent, 0)





# ---------------- Cortex explanation ----------------
def get_rent_explanation(session, location, bhk, area, baths, balcony_flag, predicted_rent):
    prompt = f"""
    Based on historical property data, estimate why the expected rent for a {bhk}BHK,
    {area} sqft property in {location} with {baths} bathrooms and balcony={'Yes' if balcony_flag==1 else 'No'}
    is around ₹{predicted_rent:,.0f} per month. 
    Explain in terms of location demand, size, and amenities.
    """

    sql = """
        SELECT SNOWFLAKE.CORTEX.COMPLETE(
            'mistral-7b',
            ?
        ) AS ANSWER
    """
    result = session.sql(sql, params=[prompt]).collect()
    return result[0]["ANSWER"]
