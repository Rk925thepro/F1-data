import streamlit as st
import requests
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="F1 Single Lap Telemetry & Maps", layout="wide")
BASE_URL = "https://api.openf1.org/v1"

@st.cache_data(ttl=3600)
def get_data(endpoint, params=None):
    response = requests.get(f"{BASE_URL}/{endpoint}", params=params)
    if response.status_code == 200:
        data = response.json()
        if data:
            return pd.DataFrame(data)
    return pd.DataFrame()

st.title("🏎️ F1 OpenF1 Single-Lap Analyzer")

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

        # --- EXPORT ALL LAPS CSV (Sidebar Button) ---
        st.sidebar.markdown("---")
        st.sidebar.subheader("📥 Export Session Data")
        
        @st.cache_data(ttl=300)
        def fetch_all_session_laps(s_key):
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

        # --- DRIVER SELECTION ---
        drivers_df = get_data("drivers", {"session_key": session_key})
        if not drivers_df.empty:
            driver_options = {f"{row.get('full_name', 'Driver')} (#{row.get('driver_number', 0)}) - {row.get('team_name', '')}": row["driver_number"] for _, row in drivers_df.iterrows()}
            selected_driver_label = st.sidebar.selectbox("Driver", list(driver_options.keys()))
            driver_number = driver_options[selected_driver_label]

            # Filter laps for this specific driver
            driver_laps = all_laps_df[all_laps_df["driver_number"] == driver_number] if not all_laps_df.empty else pd.DataFrame()

            if not driver_laps.empty and "lap_number" in driver_laps.columns:
                max_lap = int(driver_laps["lap_number"].max())
                selected_lap = st.sidebar.slider("Select Lap Number", min_value=1, max_value=max_lap, value=min(3, max_lap))
                
                # Get start and end times for the selected lap
                lap_row = driver_laps[driver_laps["lap_number"] == selected_lap]
                
                date_start, date_end = None, None
                if not lap_row.empty and "date_start" in lap_row.columns and "date_end" in lap_row.columns:
                    date_start = lap_row.iloc[0]["date_start"]
                    date_end = lap_row.iloc[0]["date_end"]

                # --- TABS FOR SINGLE LAP VIEWS ---
                tab1, tab2, tab3 = st.tabs(["🗺️ Single Lap Track Map", "📊 Single Lap Speed Trace", "⏱️ Lap Times Table"])
                
                # --- TAB 1: SINGLE LAP TRACK MAP ---
                with tab1:
                    st.subheader(f"Track Map - Driver #{driver_number} | Lap {selected_lap}")
                    map_color_metric = st.selectbox("Color Map By:", ["speed", "throttle", "brake", "n_gear"], key="map_metric")
                    
                    if pd.notna(date_start) and pd.notna(date_end):
                        with st.spinner(f"Fetching location & telemetry for Lap {selected_lap}..."):
                            loc_df = get_data("location", {
                                "session_key": session_key, 
                                "driver_number": driver_number,
                                "date>": date_start,
                                "date<": date_end
                            })
                            car_df = get_data("car_data", {
                                "session_key": session_key, 
                                "driver_number": driver_number,
                                "date>": date_start,
                                "date<": date_end
                            })
                        
                        if not loc_df.empty and not car_df.empty:
                            loc_df["date"] = pd.to_datetime(loc_df["date"], errors="coerce")
                            car_df["date"] = pd.to_datetime(car_df["date"], errors="coerce")
                            
                            merged_df = pd.merge_asof(
                                loc_df.sort_values("date"),
                                car_df.sort_values("date"),
                                on="date",
                                direction="nearest",
                                tolerance=pd.Timedelta("500ms")
                            ).dropna(subset=["x", "y", map_color_metric])
                            
                            if not merged_df.empty:
                                fig_map = px.scatter(
                                    merged_df,
                                    x="x",
                                    y="y",
                                    color=map_color_metric,
                                    color_continuous_scale="plasma",
                                    title=f"{selected_meeting_name} - Lap {selected_lap} ({map_color_metric.capitalize()})",
                                    labels={"x": "Track X", "y": "Track Y"}
                                )
                                fig_map.update_traces(marker=dict(size=4))
                                fig_map.update_layout(
                                    template="plotly_dark",
                                    xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                                    yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                                    height=650
                                )
                                st.plotly_chart(fig_map, use_container_width=True)
                            else:
                                st.warning("Could not merge coordinates with telemetry for this lap window.")
                        else:
                            st.warning("No location points returned for this specific lap timeframe.")
                    else:
                        st.warning("⚠️ Timestamp bounds are missing for this lap. Try selecting a different lap number.")

                # --- TAB 2: SINGLE LAP SPEED TRACE ---
                with tab2:
                    st.subheader(f"Speed Profile - Driver #{driver_number} | Lap {selected_lap}")
                    if pd.notna(date_start) and pd.notna(date_end):
                        with st.spinner(f"Fetching telemetry trace for Lap {selected_lap}..."):
                            lap_telemetry = get_data("car_data", {
                                "session_key": session_key,
                                "driver_number": driver_number,
                                "date>": date_start,
                                "date<": date_end
                            })
                        
                        if not lap_telemetry.empty and "speed" in lap_telemetry.columns:
                            fig_line = px.line(lap_telemetry, x="date", y="speed", title=f"Speed Trace - Lap {selected_lap}")
                            fig_line.update_layout(template="plotly_dark", hovermode="x unified")
                            st.plotly_chart(fig_line, use_container_width=True)
                        else:
                            st.warning("No speed trace telemetry found for this lap window.")
                    else:
                        st.warning("⚠️ Timestamp bounds missing for this lap.")

                # --- TAB 3: LAP SUMMARY ---
                with tab3:
                    st.subheader("Driver Lap Summary")
                    display_cols = [col for col in ["lap_number", "lap_duration", "duration_sector_1", "duration_sector_2", "duration_sector_3", "is_pit_out_lap"] if col in driver_laps.columns]
                    st.dataframe(driver_laps[display_cols], use_container_width=True)
            else:
                st.warning("⚠️ No lap data available for this driver.")
        else:
            st.warning("⚠️ No drivers found for this session.")
