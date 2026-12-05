import streamlit as st
import requests
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="F1 Telemetry & Data Explorer", layout="wide")

BASE_URL = "https://api.openf1.org/v1"

@st.cache_data(ttl=3600)
def get_data(endpoint, params=None):
    """Helper function to fetch data from OpenF1 API safely."""
    response = requests.get(f"{BASE_URL}/{endpoint}", params=params)
    if response.status_code == 200:
        return pd.DataFrame(response.json())
    return pd.DataFrame()

st.title("🏎️ F1 OpenF1 Data & Graph Generator")
st.markdown("Select a year, meeting, session, and driver to inspect telemetry and lap data.")

# --- SIDEBAR USER INPUTS ---
st.sidebar.header("Session Parameters")

# 1. Year Selection
selected_year = st.sidebar.selectbox("Year", [2026, 2025, 2024, 2023], index=1)

# Fetch meetings (Grands Prix) for that year
meetings_df = get_data("meetings", {"year": selected_year})
if meetings_df.empty:
    st.warning("No meetings found for this year.")
    st.stop()

# Map meeting names to meeting_keys
meeting_options = {row[" офіційна назва"] if " офіційна назва" in row else f"{row['meeting_name']} ({row['date_start'][:4]})": row["meeting_key"] for _, row in meetings_df.iterrows()}
# Fallback formatting if key names differ slightly
meeting_options = {}
for _, row in meetings_df.iterrows():
    name = f"{row.get('meeting_name', 'Grand Prix')} - {row.get('location', '')}"
    meeting_options[name] = row["meeting_key"]

selected_meeting_name = st.sidebar.selectbox("Grand Prix", list(meeting_options.keys()))
meeting_key = meeting_options[selected_meeting_name]

# 2. Session Type Selection (Practice, Qualifying, Race)
sessions_df = get_data("sessions", {"meeting_key": meeting_key})
if sessions_df.empty:
    st.warning("No sessions found for this Grand Prix.")
    st.stop()

session_options = {row["session_name"]: row["session_key"] for _, row in sessions_df.iterrows()}
selected_session_name = st.sidebar.selectbox("Session Type", list(session_options.keys()))
session_key = session_options[selected_session_name]

# 3. Driver Selection
drivers_df = get_data("drivers", {"session_key": session_key})
if drivers_df.empty:
    st.warning("No drivers found for this session.")
    st.stop()

driver_options = {f"{row['full_name']} (#{row['driver_number']}) - {row['team_name']}": row["driver_number"] for _, row in drivers_df.iterrows()}
selected_driver_label = st.sidebar.selectbox("Driver", list(driver_options.keys()))
driver_number = driver_options[selected_driver_label]


# --- MAIN CONTENT: DATA FETCHING & GRAPHS ---
tab1, tab2 = st.tabs(["📊 Speed Telemetry Graph", "⏱️ Lap Times Table"])

with tab1:
    st.subheader(f"Telemetry Trace: {selected_driver_label} ({selected_session_name})")
    
    # Optional Lap Number filter for telemetry
    laps_df = get_data("laps", {"session_key": session_key, "driver_number": driver_number})
    
    if not laps_df.empty:
        max_lap = int(laps_df["lap_number"].max())
        selected_lap = st.slider("Select Lap Number", min_value=1, max_value=max_lap, value=1)
        
        # Filter car data telemetry for that specific lap window or session
        # Note: car_data sample rate is high (~3.7Hz), fetching telemetry by time range of the lap is ideal
        lap_row = laps_df[laps_df["lap_number"] == selected_lap]
        
        if not lap_row.empty:
            date_start = lap_row.iloc[0]["date_start"]
            date_end = lap_row.iloc[0]["date_end"]
            
            # Fetch car telemetry data matching driver, session, and timeframe
            with st.spinner("Fetching car telemetry data from OpenF1..."):
                telemetry_df = get_data("car_data", {
                    "session_key": session_key,
                    "driver_number": driver_number,
                    "date>": date_start,
                    "date<": date_end
                })
            
            if not telemetry_df.empty and "speed" in telemetry_df.columns:
                # Create interactive Plotly chart
                fig = px.line(
                    telemetry_df, 
                    x="date", 
                    y="speed", 
                    title=f"Speed Trace - Lap {selected_lap} ({selected_driver_label})",
                    labels={"date": "Time", "speed": "Speed (km/h)"}
                )
                fig.update_layout(template="plotly_dark", hovermode="x unified")
                st.plotly_chart(fig, use_container_width=True)
                
                # Show extra telemetry metrics if available
                col1, col2, col3 = st.columns(3)
                col1.metric("Top Speed on Lap", f"{telemetry_df['speed'].max()} km/h")
                col2.metric("Max Throttle", f"{telemetry_df['throttle'].max()}%" if "throttle" in telemetry_df.columns else "N/A")
                col3.metric("Max RPM", f"{telemetry_df['rpm'].max()}" if "rpm" in telemetry_df.columns else "N/A")
            else:
                st.info("High-resolution telemetry data is limited or unavailable for this specific lap/session combination.")
        else:
            st.warning("Could not locate timestamp data for this lap.")
    else:
        st.warning("No lap data available for this driver in this session.")

with tab2:
    st.subheader("All Laps Summary")
    if not laps_df.empty:
        st.dataframe(laps_df[["lap_number", "lap_duration", "duration_sector_1", "duration_sector_2", "duration_sector_3", "is_pit_out_lap"]])
    else:
        st.write("No data to display.")
