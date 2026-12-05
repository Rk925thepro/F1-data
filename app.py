import streamlit as st
import requests
import pandas as pd
import re

st.set_page_config(page_title="F1 OpenF1 Q&A Agent", layout="centered")
BASE_URL = "https://api.openf1.org/v1"

@st.cache_data(ttl=3600)
def get_data(endpoint, params=None):
    response = requests.get(f"{BASE_URL}/{endpoint}", params=params)
    if response.status_code == 200:
        data = response.json()
        if data:
            return pd.DataFrame(data)
    return pd.DataFrame()

def format_lap_time(seconds):
    if pd.isna(seconds):
        return "N/A"
    mins = int(seconds // 60)
    secs = seconds % 60
    return f"{mins}:{secs:06.3f}" if mins > 0 else f"{secs:.3f}s"

def parse_and_answer(query):
    q = query.lower()

    # 1. Extract Year (defaults to 2025 if not specified)
    year_match = re.search(r"\b(2023|2024|2025|2026)\b", q)
    year = int(year_match.group(1)) if year_match else 2025

    # 2. Match Grand Prix / Meeting
    meetings_df = get_data("meetings", {"year": year})
    if meetings_df.empty:
        return f"I couldn't find any F1 race data for {year}.", None

    matched_meeting = None
    for _, row in meetings_df.iterrows():
        m_name = str(row.get("meeting_name", "")).lower()
        loc = str(row.get("location", "")).lower()
        country = str(row.get("country_name", "")).lower()
        
        # Check if any word from location, country, or meeting name appears in query
        keywords = [w for w in (m_name + " " + loc + " " + country).split() if len(w) > 3 and w not in ["grand", "prix", "formula"]]
        if any(k in q for k in keywords):
            matched_meeting = row
            break

    if matched_meeting is None:
        available = ", ".join(meetings_df["location"].dropna().unique().tolist())
        return f"I spotted the year **{year}**, but I couldn't match a specific Grand Prix in your question. Try mentioning a location like: *{available}*.", None

    meeting_key = matched_meeting["meeting_key"]
    meeting_title = f"{year} {matched_meeting.get('meeting_name', 'Grand Prix')}"

    # 3. Match Session Type (defaults to Race)
    sessions_df = get_data("sessions", {"meeting_key": meeting_key})
    if sessions_df.empty:
        return f"Found **{meeting_title}**, but no session data is available yet.", None

    target_session = "Race"
    if "qualifying" in q or "quali" in q:
        target_session = "Qualifying"
    elif "sprint shootout" in q or "sprint qualifying" in q:
        target_session = "Sprint Qualifying"
    elif "sprint" in q:
        target_session = "Sprint"
    elif "practice 1" in q or "fp1" in q:
        target_session = "Practice 1"
    elif "practice 2" in q or "fp2" in q:
        target_session = "Practice 2"
    elif "practice 3" in q or "fp3" in q:
        target_session = "Practice 3"

    session_row = sessions_df[sessions_df["session_name"].str.lower() == target_session.lower()]
    if session_row.empty:
        session_row = sessions_df.iloc[[-1]] # Fallback to latest session
    
    session_key = session_row.iloc[0]["session_key"]
    session_name = session_row.iloc[0]["session_name"]

    # 4. Match Driver (optional)
    drivers_df = get_data("drivers", {"session_key": session_key})
    matched_driver = None
    if not drivers_df.empty:
        for _, d_row in drivers_df.iterrows():
            full_name = str(d_row.get("full_name", "")).lower()
            last_name = str(d_row.get("last_name", "")).lower()
            acronym = str(d_row.get("name_acronym", "")).lower()
            if (last_name and len(last_name) > 2 and last_name in q) or (acronym and re.search(rf"\b{acronym}\b", q)):
                matched_driver = d_row
                break

    # 5. Determine Intent & Fetch Data
    # Intent A: Top Speed / Speed Trap
    if "speed" in q or "fast" in q and "km" in q:
        laps_df = get_data("laps", {"session_key": session_key})
        if laps_df.empty or "st_speed" not in laps_df.columns:
            return f"Speed trap data isn't available for **{meeting_title} ({session_name})**.", None
        
        if matched_driver is not None:
            d_num = matched_driver["driver_number"]
            d_laps = laps_df[laps_df["driver_number"] == d_num].dropna(subset=["st_speed"])
            if d_laps.empty:
                return f"No speed trap data found for **{matched_driver['full_name']}** in {meeting_title} ({session_name}).", None
            top_speed = d_laps["st_speed"].max()
            return f"**{matched_driver['full_name']}** hit a top speed trap of **{top_speed} km/h** during the **{meeting_title} ({session_name})**.", d_laps[["lap_number", "st_speed", "lap_duration"]]
        else:
            merged = laps_df.dropna(subset=["st_speed"]).merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left")
            leaderboard = merged.groupby(["full_name", "team_name"])["st_speed"].max().reset_index().sort_values(by="st_speed", ascending=False)
            top = leaderboard.iloc[0]
            return f"**{top['full_name']}** ({top['team_name']}) recorded the highest speed trap at **{top['st_speed']} km/h** in **{meeting_title} ({session_name})**.", leaderboard

    # Intent B: Pit Stops
    if "pit" in q:
        pit_df = get_data("pit", {"session_key": session_key})
        if pit_df.empty:
            return f"No pit stop records found for **{meeting_title} ({session_name})**.", None
        merged = pit_df.merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left")
        if matched_driver is not None:
            d_pits = merged[merged["driver_number"] == matched_driver["driver_number"]]
            return f"**{matched_driver['full_name']}** made **{len(d_pits)} pit stop(s)** during the **{meeting_title} ({session_name})**.", d_pits[["lap_number", "pit_duration"]]
        return f"Here are all pit stops recorded during the **{meeting_title} ({session_name})**:", merged[["full_name", "team_name", "lap_number", "pit_duration"]]

    # Intent C: Lap Times (Specific Driver or Overall Fastest Lap)
    if "lap" in q or "time" in q or "fastest" in q or matched_driver is not None:
        laps_df = get_data("laps", {"session_key": session_key})
        if laps_df.empty or "lap_duration" not in laps_df.columns:
            return f"Lap time data isn't available for **{meeting_title} ({session_name})**.", None
        
        valid_laps = laps_df.dropna(subset=["lap_duration"])
        if matched_driver is not None:
            d_num = matched_driver["driver_number"]
            d_laps = valid_laps[valid_laps["driver_number"] == d_num].copy()
            if d_laps.empty:
                return f"No valid timed laps found for **{matched_driver['full_name']}** in {meeting_title} ({session_name}).", None
            best_row = d_laps.loc[d_laps["lap_duration"].idxmin()]
            d_laps["Formatted Time"] = d_laps["lap_duration"].apply(format_lap_time)
            return (
                f"**{matched_driver['full_name']}** completed **{len(d_laps)} timed laps** in the **{meeting_title} ({session_name})**. "
                f"Their fastest lap was **{format_lap_time(best_row['lap_duration'])}** on Lap {int(best_row['lap_number'])}.",
                d_laps[["lap_number", "Formatted Time", "duration_sector_1", "duration_sector_2", "duration_sector_3"]]
            )
        else:
            merged = valid_laps.merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left")
            best_overall = merged.loc[merged["lap_duration"].idxmin()]
            leaderboard = merged.groupby(["full_name", "team_name"])["lap_duration"].min().reset_index().sort_values(by="lap_duration")
            leaderboard["Best Lap"] = leaderboard["lap_duration"].apply(format_lap_time)
            return (
                f"The fastest lap of the **{meeting_title} ({session_name})** was set by **{best_overall['full_name']}** "
                f"with a time of **{format_lap_time(best_overall['lap_duration'])}** on Lap {int(best_overall['lap_number'])}.",
                leaderboard[["full_name", "team_name", "Best Lap"]]
            )

    # Intent D: Default / Results / Winner / Standings
    pos_df = get_data("position", {"session_key": session_key})
    if not pos_df.empty and not drivers_df.empty:
        pos_df["date"] = pd.to_datetime(pos_df["date"], errors="coerce")
        latest_pos = pos_df.sort_values("date").groupby("driver_number").last().reset_index()
        results = latest_pos.merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left").sort_values(by="position")
        winner = results.iloc[0]
        return (
            f"**{winner['full_name']}** ({winner['team_name']}) finished **P1** in the **{meeting_title} ({session_name})**.",
            results[["position", "full_name", "team_name"]]
        )

    return f"I found **{meeting_title} ({session_name})**, but couldn't pull the specific stats for that question. Try asking about lap times, speed traps, or race results!", None

# --- CHAT INTERFACE ---
st.title("🏎️ F1 Data Agent")
st.caption("Ask any question about F1 sessions, drivers, lap times, speeds, or pit stops (2023–2026).")

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Ask me anything! For example:\n- *Who won the 2024 Monza race?*\n- *What was Verstappen's fastest lap in 2025 Silverstone qualifying?*\n- *Who had the top speed at Bahrain 2024?*"}
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "data" in msg and msg["data"] is not None:
            st.dataframe(msg["data"], use_container_width=True, hide_index=True)

if prompt := st.chat_input("Ask about a driver, track, year, or stat..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Extracting keywords and checking OpenF1..."):
            answer_text, result_df = parse_and_answer(prompt)
            st.markdown(answer_text)
            if result_df is not None and not result_df.empty:
                st.dataframe(result_df, use_container_width=True, hide_index=True)
            st.session_state.messages.append({"role": "assistant", "content": answer_text, "data": result_df})
