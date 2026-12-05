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

# --- MASSIVE KEYWORD & SYNONYM DICTIONARIES ---
TRACK_ALIASES = {
    "monza": "monza", "italy": "monza", "italian": "monza", "temple of speed": "monza",
    "silverstone": "silverstone", "britain": "silverstone", "british": "silverstone", "uk": "silverstone", "england": "silverstone",
    "spa": "spa", "belgium": "spa", "belgian": "spa", "francorchamps": "spa",
    "monaco": "monaco", "monte carlo": "monaco",
    "suzuka": "suzuka", "japan": "suzuka", "japanese": "suzuka",
    "interlagos": "são paulo", "brazil": "são paulo", "brazilian": "são paulo", "sao paulo": "são paulo",
    "cota": "austin", "austin": "austin", "texas": "austin", "usa": "austin", "united states": "austin",
    "miami": "miami", "florida": "miami",
    "vegas": "las vegas", "las vegas": "las vegas", "nevada": "las vegas",
    "bahrain": "sakhir", "sakhir": "sakhir",
    "jeddah": "jeddah", "saudi": "jeddah", "saudi arabia": "jeddah",
    "melbourne": "melbourne", "australia": "melbourne", "australian": "melbourne", "albert park": "melbourne",
    "imola": "imola", "emilia": "imola", "romagna": "imola",
    "montreal": "montréal", "canada": "montréal", "canadian": "montréal",
    "barcelona": "barcelona", "spain": "barcelona", "spanish": "barcelona", "catalunya": "barcelona",
    "spielberg": "spielberg", "austria": "spielberg", "austrian": "spielberg", "red bull ring": "spielberg",
    "hungaroring": "budapest", "hungary": "budapest", "hungarian": "budapest", "budapest": "budapest",
    "zandvoort": "zandvoort", "dutch": "zandvoort", "netherlands": "zandvoort",
    "baku": "baku", "azerbaijan": "baku",
    "singapore": "marina bay", "marina bay": "marina bay",
    "mexico": "mexico city", "mexican": "mexico city", "hermanos rodriguez": "mexico city",
    "lusail": "lusail", "qatar": "lusail",
    "abu dhabi": "yas island", "yas marina": "yas island", "yas": "yas island", "uae": "yas island",
    "shanghai": "shanghai", "china": "shanghai", "chinese": "shanghai"
}

SESSION_KEYWORDS = {
    "Practice 1": ["fp1", "practice 1", "first practice", "free practice 1", "p1 session"],
    "Practice 2": ["fp2", "practice 2", "second practice", "free practice 2", "p2 session"],
    "Practice 3": ["fp3", "practice 3", "third practice", "free practice 3", "p3 session"],
    "Sprint Qualifying": ["sprint qualifying", "sprint quali", "sprint shootout", "shootout", "sq"],
    "Sprint": ["sprint race", "sprint"],
    "Qualifying": ["qualifying", "quali", "qual", "pole position", "pole", "q1", "q2", "q3", "grid"],
    "Race": ["race", "grand prix", "gp", "feature", "main event", "sunday"]
}

INTENT_KEYWORDS = {
    "speed": [
        "speed", "top speed", "fastest speed", "speed trap", "km/h", "kmh", "mph", "velocity",
        "straight line", "max speed", "highest speed", "slowest speed", "kph"
    ],
    "pit": [
        "pit", "pits", "pit stop", "pitstop", "pit stops", "pitstops", "box", "boxed",
        "boxing", "pit lane", "pitlane", "undercut", "overcut", "stop duration", "pit time"
    ],
    "tires": [
        "tire", "tires", "tyre", "tyres", "compound", "compounds", "soft", "softs",
        "medium", "mediums", "hard", "hards", "inter", "inters", "intermediate", "wet", "wets",
        "stint", "stints", "tire age", "tyre age", "rubber", "deg", "degradation"
    ],
    "weather": [
        "weather", "rain", "raining", "temperature", "temp", "track temp", "air temp",
        "humidity", "wind", "wind speed", "forecast", "sunny", "wet track", "dry track", "degrees"
    ],
    "race_control": [
        "safety car", "vsc", "virtual safety car", "red flag", "yellow flag", "green flag",
        "black flag", "penalty", "penalties", "investigation", "stewards", "incident", "crash",
        "collision", "track limits", "drs", "race control", "flag", "flags", "sc"
    ],
    "radio": [
        "radio", "team radio", "message", "messages", "audio", "said", "complain", "complaining",
        "engineer", "comms", "communication", "voice"
    ],
    "sectors": [
        "sector", "sectors", "sector 1", "sector 2", "sector 3", "s1", "s2", "s3",
        "purple sector", "split", "splits", "mini sector"
    ],
    "laps": [
        "lap", "laps", "lap time", "lap times", "laptime", "laptimes", "fastest lap",
        "best lap", "quickest lap", "pace", "race pace", "average lap", "slowest lap",
        "purple lap", "lap duration", "how many laps", "lap count", "total laps"
    ],
    "position": [
        "place", "placed", "position", "positions", "pos", "finish", "finished", "finishing",
        "result", "results", "standing", "standings", "leaderboard", "classification",
        "order", "rank", "ranked", "ranking", "podium", "podiums", "top 3", "top 5", "top 10",
        "points", "win", "won", "winner", "victorious", "victory", "champion", "beat",
        "ahead", "behind", "dnf", "last place", "first", "second", "third", "fourth", "fifth",
        "sixth", "seventh", "eighth", "ninth", "tenth", "1st", "2nd", "3rd", "4th", "5th",
        "6th", "7th", "8th", "9th", "10th", "11th", "12th", "13th", "14th", "15th", "16th",
        "17th", "18th", "19th", "20th", "p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9",
        "p10", "p11", "p12", "p13", "p14", "p15", "p16", "p17", "p18", "p19", "p20"
    ]
}

ORDINAL_MAP = {
    "first": 1, "1st": 1, "p1": 1, "winner": 1, "won": 1, "win": 1,
    "second": 2, "2nd": 2, "p2": 2, "runner up": 2, "runner-up": 2,
    "third": 3, "3rd": 3, "p3": 3,
    "fourth": 4, "4th": 4, "p4": 4,
    "fifth": 5, "5th": 5, "p5": 5,
    "sixth": 6, "6th": 6, "p6": 6,
    "seventh": 7, "7th": 7, "p7": 7,
    "eighth": 8, "8th": 8, "p8": 8,
    "ninth": 9, "9th": 9, "p9": 9,
    "tenth": 10, "10th": 10, "p10": 10,
    "eleventh": 11, "11th": 11, "p11": 11,
    "twelfth": 12, "12th": 12, "p12": 12,
    "thirteenth": 13, "13th": 13, "p13": 13,
    "fourteenth": 14, "14th": 14, "p14": 14,
    "fifteenth": 15, "15th": 15, "p15": 15,
    "sixteenth": 16, "16th": 16, "p16": 16,
    "seventeenth": 17, "17th": 17, "p17": 17,
    "eighteenth": 18, "18th": 18, "p18": 18,
    "nineteenth": 19, "19th": 19, "p19": 19,
    "twentieth": 20, "20th": 20, "p20": 20
}

def extract_target_position(q):
    # Check phrases like "place 4", "position 7", "pos 12", "finished 5"
    num_match = re.search(r"\b(?:place|position|pos|finished|finish|ranked|rank)\s*#?(\d{1,2})\b", q)
    if num_match:
        return int(num_match.group(1))
    # Check ordinals like "3rd", "p4", "fifth"
    for word, pos in ORDINAL_MAP.items():
        if re.search(rf"\b{re.escape(word)}\b", q):
            return pos
    return None

def parse_and_answer(query):
    q = query.lower().strip()

    # 1. Extract Year (defaults to 2025)
    year_match = re.search(r"\b(2023|2024|2025|2026)\b", q)
    year = int(year_match.group(1)) if year_match else 2025

    # 2. Match Grand Prix / Meeting (using both aliases and API fields)
    meetings_df = get_data("meetings", {"year": year})
    if meetings_df.empty:
        return f"I couldn't find any F1 race data for **{year}**.", None

    matched_meeting = None
    # First pass: check known track aliases
    for alias, canonical in TRACK_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", q):
            for _, row in meetings_df.iterrows():
                combined = f"{row.get('meeting_name', '')} {row.get('location', '')} {row.get('country_name', '')}".lower()
                if canonical in combined:
                    matched_meeting = row
                    break
        if matched_meeting is not None:
            break

    # Second pass: fallback to direct word matching against API columns
    if matched_meeting is None:
        for _, row in meetings_df.iterrows():
            m_name = str(row.get("meeting_name", "")).lower()
            loc = str(row.get("location", "")).lower()
            country = str(row.get("country_name", "")).lower()
            keywords = [w for w in (m_name + " " + loc + " " + country).split() if len(w) > 3 and w not in ["grand", "prix", "formula"]]
            if any(re.search(rf"\b{re.escape(k)}\b", q) for k in keywords):
                matched_meeting = row
                break

    if matched_meeting is None:
        available = ", ".join(meetings_df["location"].dropna().unique().tolist())
        return f"I spotted the year **{year}**, but couldn't match a Grand Prix in your question. Try mentioning one of these locations: *{available}*.", None

    meeting_key = matched_meeting["meeting_key"]
    meeting_title = f"{year} {matched_meeting.get('meeting_name', 'Grand Prix')}"

    # 3. Match Session Type (defaults to Race)
    sessions_df = get_data("sessions", {"meeting_key": meeting_key})
    if sessions_df.empty:
        return f"Found **{meeting_title}**, but no session data is available yet.", None

    target_session = "Race"
    for sess_name, kw_list in SESSION_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(kw)}\b", q) for kw in kw_list):
            target_session = sess_name
            break

    session_row = sessions_df[sessions_df["session_name"].str.lower() == target_session.lower()]
    if session_row.empty:
        session_row = sessions_df.iloc[[-1]]
    
    session_key = session_row.iloc[0]["session_key"]
    session_name = session_row.iloc[0]["session_name"]

    # 4. Match Driver (First name, Last name, Full name, Acronym, or Car Number)
    drivers_df = get_data("drivers", {"session_key": session_key})
    matched_driver = None
    if not drivers_df.empty:
        for _, d_row in drivers_df.iterrows():
            first_name = str(d_row.get("first_name", "")).lower()
            last_name = str(d_row.get("last_name", "")).lower()
            acronym = str(d_row.get("name_acronym", "")).lower()
            d_num = str(d_row.get("driver_number", ""))

            if (last_name and len(last_name) > 2 and re.search(rf"\b{re.escape(last_name)}\b", q)) or \
               (first_name and len(first_name) > 2 and re.search(rf"\b{re.escape(first_name)}\b", q)) or \
               (acronym and re.search(rf"\b{re.escape(acronym)}\b", q)) or \
               (d_num and re.search(rf"(?:#|car\s+|number\s+){re.escape(d_num)}\b", q)):
                matched_driver = d_row
                break

    # 5. Score Intents based on hundreds of keywords
    detected_intents = set()
    for intent, kw_list in INTENT_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(kw)}\b", q) for kw in kw_list):
            detected_intents.add(intent)

    target_pos = extract_target_position(q)
    if target_pos is not None:
        detected_intents.add("position")

    # --- EXECUTE MATCHED INTENT ---

    # INTENT 1: WEATHER
    if "weather" in detected_intents:
        w_df = get_data("weather", {"session_key": session_key})
        if w_df.empty:
            return f"No weather data recorded for **{meeting_title} ({session_name})**.", None
        avg_air = w_df["air_temperature"].mean()
        avg_track = w_df["track_temperature"].mean()
        rained = "Yes" if w_df["rainfall"].max() > 0 else "No"
        return (
            f"During the **{meeting_title} ({session_name})**, the average air temperature was **{avg_air:.1f}°C**, "
            f"track temperature was **{avg_track:.1f}°C**, and rainfall occurred: **{rained}**.",
            w_df[["date", "air_temperature", "track_temperature", "humidity", "wind_speed", "rainfall"]].tail(20)
        )

    # INTENT 2: RACE CONTROL (Flags, Safety Cars, Penalties)
    if "race_control" in detected_intents:
        rc_df = get_data("race_control", {"session_key": session_key})
        if rc_df.empty:
            return f"No race control messages found for **{meeting_title} ({session_name})**.", None
        if "safety car" in q or "vsc" in q:
            rc_df = rc_df[rc_df["message"].str.contains("SAFETY CAR", case=False, na=False)]
        elif "red flag" in q:
            rc_df = rc_df[rc_df["flag"].str.contains("RED", case=False, na=False)]
        elif "penalty" in q or "penalties" in q:
            rc_df = rc_df[rc_df["message"].str.contains("PENALTY|INVESTIGATION", case=False, na=False)]
        
        cols = [c for c in ["lap_number", "category", "flag", "message"] if c in rc_df.columns]
        return f"Found **{len(rc_df)} race control log(s)** for **{meeting_title} ({session_name})**:", rc_df[cols]

    # INTENT 3: TEAM RADIO
    if "radio" in detected_intents:
        params = {"session_key": session_key}
        if matched_driver is not None:
            params["driver_number"] = matched_driver["driver_number"]
        radio_df = get_data("team_radio", params)
        if radio_df.empty:
            return f"No team radio clips found for **{meeting_title} ({session_name})**.", None
        merged = radio_df.merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left")
        return f"Found **{len(merged)} team radio recording(s)** in **{meeting_title} ({session_name})**:", merged[["date", "full_name", "team_name", "recording_url"]]

    # INTENT 4: TIRES / STINTS
    if "tires" in detected_intents:
        stints_df = get_data("stints", {"session_key": session_key})
        if stints_df.empty:
            return f"Tire stint data is unavailable for **{meeting_title} ({session_name})**.", None
        merged = stints_df.merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left")
        if matched_driver is not None:
            d_stints = merged[merged["driver_number"] == matched_driver["driver_number"]]
            compounds = " → ".join(d_stints["compound"].dropna().tolist())
            return f"**{matched_driver['full_name']}** ran **{len(d_stints)} stint(s)** ({compounds}) in **{meeting_title} ({session_name})**:", d_stints[["stint_number", "compound", "lap_start", "lap_end", "tyre_age_at_start"]]
        return f"Here is the tire strategy breakdown for **{meeting_title} ({session_name})**:", merged[["full_name", "stint_number", "compound", "lap_start", "lap_end"]]

    # INTENT 5: PIT STOPS
    if "pit" in detected_intents:
        pit_df = get_data("pit", {"session_key": session_key})
        if pit_df.empty:
            return f"No pit stop records found for **{meeting_title} ({session_name})**.", None
        merged = pit_df.merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left")
        if matched_driver is not None:
            d_pits = merged[merged["driver_number"] == matched_driver["driver_number"]]
            return f"**{matched_driver['full_name']}** made **{len(d_pits)} pit stop(s)** during **{meeting_title} ({session_name})**:", d_pits[["lap_number", "pit_duration"]]
        return f"Recorded **{len(merged)} total pit stops** in **{meeting_title} ({session_name})**:", merged[["full_name", "team_name", "lap_number", "pit_duration"]]

    # INTENT 6: TOP SPEED / SPEED TRAP
    if "speed" in detected_intents:
        laps_df = get_data("laps", {"session_key": session_key})
        if laps_df.empty or "st_speed" not in laps_df.columns:
            return f"Speed trap data isn't available for **{meeting_title} ({session_name})**.", None
        if matched_driver is not None:
            d_laps = laps_df[laps_df["driver_number"] == matched_driver["driver_number"]].dropna(subset=["st_speed"])
            if d_laps.empty:
                return f"No speed trap data found for **{matched_driver['full_name']}**.", None
            top_speed = d_laps["st_speed"].max()
            return f"**{matched_driver['full_name']}** hit a top speed trap of **{top_speed} km/h** in **{meeting_title} ({session_name})**.", d_laps[["lap_number", "st_speed", "lap_duration"]]
        merged = laps_df.dropna(subset=["st_speed"]).merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left")
        leaderboard = merged.groupby(["full_name", "team_name"])["st_speed"].max().reset_index().sort_values(by="st_speed", ascending=False)
        top = leaderboard.iloc[0]
        return f"**{top['full_name']}** ({top['team_name']}) hit the highest speed trap at **{top['st_speed']} km/h** in **{meeting_title} ({session_name})**.", leaderboard

    # INTENT 7: POSITION / PLACE / STANDINGS / PODIUM
    if "position" in detected_intents:
        pos_df = get_data("position", {"session_key": session_key})
        if pos_df.empty or drivers_df.empty:
            return f"Classification/position data is unavailable for **{meeting_title} ({session_name})**.", None
        pos_df["date"] = pd.to_datetime(pos_df["date"], errors="coerce")
        latest_pos = pos_df.sort_values("date").groupby("driver_number").last().reset_index()
        results = latest_pos.merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left").sort_values(by="position")

        # Specific driver's finishing position
        if matched_driver is not None:
            d_res = results[results["driver_number"] == matched_driver["driver_number"]]
            if not d_res.empty:
                p = int(d_res.iloc[0]["position"])
                return f"**{matched_driver['full_name']}** finished in **P{p}** (Place #{p}) in the **{meeting_title} ({session_name})**.", results[["position", "full_name", "team_name"]]
        
        # Specific ordinal place (e.g., "Who got 3rd place?", "Who finished P5?")
        if target_pos is not None:
            p_res = results[results["position"] == target_pos]
            if not p_res.empty:
                row = p_res.iloc[0]
                return f"**{row['full_name']}** ({row['team_name']}) finished in **P{target_pos}** in the **{meeting_title} ({session_name})**.", results[["position", "full_name", "team_name"]]

        # Podium query
        if "podium" in q:
            podium = results.head(3)
            names = ", ".join([f"P{int(r['position'])} {r['full_name']}" for _, r in podium.iterrows()])
            return f"The podium for the **{meeting_title} ({session_name})** was: **{names}**.", podium[["position", "full_name", "team_name"]]

        # Last place query
        if "last" in q:
            last_row = results.iloc[-1]
            return f"**{last_row['full_name']}** ({last_row['team_name']}) finished last in **P{int(last_row['position'])}** in the **{meeting_title} ({session_name})**.", results[["position", "full_name", "team_name"]]

        winner = results.iloc[0]
        return f"**{winner['full_name']}** ({winner['team_name']}) finished **P1** in the **{meeting_title} ({session_name})**.", results[["position", "full_name", "team_name"]]

    # INTENT 8: LAPS / SECTORS / PACE (or default when a driver is named)
    if "laps" in detected_intents or "sectors" in detected_intents or matched_driver is not None:
        laps_df = get_data("laps", {"session_key": session_key})
        if laps_df.empty or "lap_duration" not in laps_df.columns:
            return f"Lap time data isn't available for **{meeting_title} ({session_name})**.", None
        
        valid_laps = laps_df.dropna(subset=["lap_duration"])
        if matched_driver is not None:
            d_laps = valid_laps[valid_laps["driver_number"] == matched_driver["driver_number"]].copy()
            if d_laps.empty:
                return f"No valid timed laps found for **{matched_driver['full_name']}** in {meeting_title} ({session_name}).", None
            best_row = d_laps.loc[d_laps["lap_duration"].idxmin()]
            d_laps["Formatted Time"] = d_laps["lap_duration"].apply(format_lap_time)
            cols = [c for c in ["lap_number", "Formatted Time", "duration_sector_1", "duration_sector_2", "duration_sector_3"] if c in d_laps.columns]
            return (
                f"**{matched_driver['full_name']}** completed **{len(d_laps)} timed laps** in the **{meeting_title} ({session_name})**. "
                f"Fastest lap: **{format_lap_time(best_row['lap_duration'])}** (Lap {int(best_row['lap_number'])}).",
                d_laps[cols]
            )
        else:
            merged = valid_laps.merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left")
            best_overall = merged.loc[merged["lap_duration"].idxmin()]
            leaderboard = merged.groupby(["full_name", "team_name"])["lap_duration"].min().reset_index().sort_values(by="lap_duration")
            leaderboard["Best Lap"] = leaderboard["lap_duration"].apply(format_lap_time)
            return (
                f"Fastest lap of **{meeting_title} ({session_name})**: **{best_overall['full_name']}** "
                f"with **{format_lap_time(best_overall['lap_duration'])}** on Lap {int(best_overall['lap_number'])}.",
                leaderboard[["full_name", "team_name", "Best Lap"]]
            )

    # FALLBACK: Show final classification
    pos_df = get_data("position", {"session_key": session_key})
    if not pos_df.empty and not drivers_df.empty:
        pos_df["date"] = pd.to_datetime(pos_df["date"], errors="coerce")
        latest_pos = pos_df.sort_values("date").groupby("driver_number").last().reset_index()
        results = latest_pos.merge(drivers_df[["driver_number", "full_name", "team_name"]], on="driver_number", how="left").sort_values(by="position")
        winner = results.iloc[0]
        return f"**{winner['full_name']}** ({winner['team_name']}) finished **P1** in the **{meeting_title} ({session_name})**.", results[["position", "full_name", "team_name"]]

    return f"Found **{meeting_title} ({session_name})**, but couldn't pull stats for that query. Try asking about finishing positions, fastest laps, tires, pit stops, weather, or flags!", None

# --- CHAT INTERFACE ---
st.title("🏎️ F1 Data Agent")
st.caption("Ask anything about F1 positions, podiums, lap times, tire strategies, pit stops, speeds, weather, or safety cars (2023–2026).")

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Ask me anything about F1! Examples:\n"
                       "- *Who got 3rd place at Silverstone 2024?*\n"
                       "- *What position did Leclerc finish in Monaco 2024?*\n"
                       "- *What tires did Norris use in 2025 Miami?*\n"
                       "- *Were there any safety cars in 2024 Interlagos?*"
        }
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "data" in msg and msg["data"] is not None:
            st.dataframe(msg["data"], use_container_width=True, hide_index=True)

if prompt := st.chat_input("Ask about any driver, position, track, tire, or stat..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Scanning keywords and querying OpenF1..."):
            answer_text, result_df = parse_and_answer(prompt)
            st.markdown(answer_text)
            if result_df is not None and not result_df.empty:
                st.dataframe(result_df, use_container_width=True, hide_index=True)
            st.session_state.messages.append({"role": "assistant", "content": answer_text, "data": result_df})
