import streamlit as st
import requests
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="F1 Telemetry Explorer", layout="wide")
BASE_URL = "https://api.openf1.org/v1"

@st.cache_data(ttl=3600)
def get_data(endpoint, params=None):
    response = requests.get(f"{BASE_URL}/{endpoint}", params=params)
    if response.status_code == 200:
        data = response.json()
        if data:
            return pd.DataFrame(data)
    return pd.DataFrame()

st.title("🏎️ F1 OpenF1 Data & Graph Generator")

selected_year = st.sidebar.selectbox("Year", [2026, 2025, 2024, 2023], index=1)
meetings_df = get_data("meetings", {"year": selected_year})

if not meetings_df.empty:
    meeting_options = {f"{row.get('meeting_name', 'Grand Prix')} - {row.get('location', '')}": row["meeting_key"] for _, row in meetings_df.iterrows()}
    selected_meeting_name = st.sidebar.selectbox("Grand Prix", list(meeting_options.keys()))
    meeting_key = meeting_options[selected_meeting_name]

    sessions_df = get_data("sessions", {"meeting_key": meeting_key})
    if not sessions_df.empty:
        session_options = {row["session_name"]: row["session_key"] for _, row in sessions_df.iterrows()}
        selected_session_name = st.sidebar.selectbox("Session Type", list(session_options.keys()))
        session_key = session_options[selected_session_name]

        drivers_df = get_data("drivers", {"session_key": session_key})
        if not drivers_df.empty:
            driver_options = {f"{row.get('full_name', 'Driver')} (#{row.get('driver_number', 0)}) - {row.get('team_name', '')}": row["driver_number"] for _, row in drivers_df.iterrows()}
            selected_driver_label = st.sidebar.selectbox("Driver", list(driver_options.keys()))
            driver_number = driver_options[selected_driver_label]

            # Fetch all laps for this driver
            laps_df = get_data("laps", {"session_key": session_key, "driver_number": driver_number})
            
            tab1, tab2 = st.tabs(["📊 Speed Telemetry", "⏱️ All Lap Times"])
            
            with tab1:
                max_lap = int(laps_df["lap_number"].max()) if not laps_df.empty and "lap_number" in laps_df.columns else 20
                selected_lap = st.slider("Select Lap Number", min_value=1, max_value=max_lap, value=min(3, max_lap))
                
                with st.spinner("Fetching car telemetry data from OpenF1..."):
                    # Try fetching with lap timestamps first if available
                    telemetry_df = pd.DataFrame()
                    if not laps_df.empty and "lap_number" in laps_df.columns:
                        lap_row = laps_df[laps_df["lap_number"] == selected_lap]
                        if not lap_row.empty and "date_start" in lap_row.columns and "date_end" in lap_row.columns:
                            d_start = lap_row.iloc[0]["date_start"]
                            d_end = lap_row.iloc[0]["date_end"]
                            if pd.notna(d_start) and pd.notna(d_end):
                                telemetry_df = get_data("car_data", {
                                    "session_key": session_key,
                                    "driver_number": driver_number,
                                    "date>": d_start,
                                    "date<": d_end
                                })
                    
                    # Fallback: If lap timestamps were missing, pull general driver telemetry for the session
                    if telemetry_df.empty:
                        telemetry_df = get_data("car_data", {
                            "session_key": session_key,
                            "driver_number": driver_number
                        })
                
                if not telemetry_df.empty and "speed" in telemetry_df.columns:
                    # If we pulled the whole session, slice a sample window so the graph renders quickly and clearly
                    if len(telemetry_df) > 5000:
                        telemetry_df = telemetry_df.head(5000)
                        st.info("ℹ️ Displaying telemetry data stream sample for this session.")
                    
                    fig = px.line(telemetry_df, x="date", y="speed", title=f"Speed Trace - Driver #{driver_number}")
                    fig.update_layout(template="plotly_dark", hovermode="x unified")
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.warning("⚠️ No high-speed telemetry records found for this session/driver combination.")
            
            with tab2:
                st.subheader("Driver Lap Summary")
                if not laps_df.empty:
                    display_cols = [col for col in ["lap_number", "lap_duration", "duration_sector_1", "duration_sector_2", "duration_sector_3", "is_pit_out_lap"] if col in laps_df.columns]
                    st.dataframe(laps_df[display_cols], use_container_width=True)
                else:
                    st.write("No lap summary available.")
        else:
            st.warning("⚠️ No drivers found for this session.")
