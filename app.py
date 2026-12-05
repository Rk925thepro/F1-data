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

# --- SIDEBAR CONFIGURATION ---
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

        # --- DOWNLOAD ALL LAP TIMES FOR THE SESSION ---
        st.sidebar.markdown("---")
        st.sidebar.subheader("📥 Export Session Data")
        
        @st.cache_data(ttl=300)
        def fetch_all_session_laps(s_key):
            # Fetching all laps for the session key without filtering by driver_number gets everyone
            return get_data("laps", {"session_key": s_key})

        all_laps_df = fetch_all_session_laps(session_key)

        if not all_laps_df.empty:
            csv_data = all_laps_df.to_csv(index=False).encode('utf-8')
            st.sidebar.download_button(
                label="📥 Download All Laps (CSV)",
                data=csv_data,
                file_name=f"f1_{selected_year}_{selected_meeting_name}_{selected_session_name}_all_laps.csv".lower().replace(" ", "_"),
                mime="text/csv",
            )
        else:
            st.sidebar.info("Loading session laps for export...")

        # --- DRIVER SELECTION & TELEMETRY ---
        drivers_df = get_data("drivers", {"session_key": session_key})
        if not drivers_df.empty:
            driver_options = {f"{row.get('full_name', 'Driver')} (#{row.get('driver_number', 0)}) - {row.get('team_name', '')}": row["driver_number"] for _, row in drivers_df.iterrows()}
            selected_driver_label = st.sidebar.selectbox("Driver", list(driver_options.keys()))
            driver_number = driver_options[selected_driver_label]

            tab1, tab2 = st.tabs(["📊 Speed Telemetry", "⏱️ Driver Lap Summary"])
            
            with tab1:
                driver_laps = all_laps_df[all_laps_df["driver_number"] == driver_number] if not all_laps_df.empty else pd.DataFrame()
                max_lap = int(driver_laps["lap_number"].max()) if not driver_laps.empty and "lap_number" in driver_laps.columns else 20
                selected_lap = st.slider("Select Lap Number", min_value=1, max_value=max_lap, value=min(3, max_lap))
                
                with st.spinner("Fetching car telemetry data from OpenF1..."):
                    telemetry_df = pd.DataFrame()
                    if not driver_laps.empty and "lap_number" in driver_laps.columns:
                        lap_row = driver_laps[driver_laps["lap_number"] == selected_lap]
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
                    
                    if telemetry_df.empty:
                        telemetry_df = get_data("car_data", {
                            "session_key": session_key,
                            "driver_number": driver_number
                        })
                
                if not telemetry_df.empty and "speed" in telemetry_df.columns:
                    if len(telemetry_df) > 5000:
                        telemetry_df = telemetry_df.head(5000)
                        st.info("ℹ️ Displaying telemetry data stream sample for this session.")
                    
                    fig = px.line(telemetry_df, x="date", y="speed", title=f"Speed Trace - Driver #{driver_number} (Lap {selected_lap})")
                    fig.update_layout(template="plotly_dark", hovermode="x unified")
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.warning("⚠️ No high-speed telemetry records found for this session/driver combination.")
            
            with tab2:
                st.subheader("All Driver Laps Summary")
                if not all_laps_df.empty:
                    display_cols = [col for col in ["driver_number", "lap_number", "lap_duration", "duration_sector_1", "duration_sector_2", "duration_sector_3", "is_pit_out_lap"] if col in all_laps_df.columns]
                    st.dataframe(all_laps_df[display_cols], use_container_width=True)
                else:
                    st.write("No lap summary available.")
        else:
            st.warning("⚠️ No drivers found for this session.")
