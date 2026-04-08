import streamlit as st
import requests
from datetime import time

st.set_page_config(
    page_title="TennisKhelo — Tournament Planning Assistant",
    page_icon="🎾",
    layout="wide"
)

# ── Styling ───────────────────────────────────────────────
st.markdown("""
<style>
.risk-banner {
    padding: 20px;
    border-radius: 10px;
    text-align: center;
    font-size: 24px;
    font-weight: bold;
    margin: 10px 0;
    color: white;
}
.risk-low        { background-color: #145a32; }
.risk-manageable { background-color: #1a4a8a; }
.risk-tight      { background-color: #b94a00; }
.risk-high       { background-color: #7b0000; }

/* ✅ MINT + LAVENDER CARD */
div[data-testid="stMetric"] {
    background: linear-gradient(135deg, #e8fdf5 0%, #f3ecff 100%);
    border-radius: 14px;
    padding: 15px;
    border: 1px solid #e0d4ff;
    box-shadow: 0 3px 10px rgba(0,0,0,0.05);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}

/* ✨ HOVER EFFECT */
div[data-testid="stMetric"]:hover {
    transform: translateY(-3px);
    box-shadow: 0 6px 16px rgba(0,0,0,0.08);
}

/* TEXT */
div[data-testid="stMetricValue"] {
    color: #2b2b3c !important;
    font-size: 28px !important;
    font-weight: bold !important;
}
div[data-testid="stMetricLabel"] {
    color: #6a5f85 !important;
}

/* CHAT (UNCHANGED) */
div[data-testid="stChatMessage"] {
    background-color: #f5f0e8;
    border-radius: 10px;
    padding: 10px;
    margin: 5px 0;
    border: 1px solid rgba(0,0,0,0.1);
}
div[data-testid="stChatMessage"] p,
div[data-testid="stChatMessage"] li,
div[data-testid="stChatMessage"] span {
    color: #1a1a2e !important;
}

/* BUTTON */
.stButton > button {
    background-color: #1a4a8a !important;
    color: white !important;
    border: none !important;
    font-weight: bold !important;
    font-size: 16px !important;
}
.stButton > button:hover {
    background-color: #0d2d5e !important;
}
</style>
""", unsafe_allow_html=True)

# ── Session state init ────────────────────────────────────
if "chat_history"      not in st.session_state:
    st.session_state["chat_history"]      = []
if "calculator_result" not in st.session_state:
    st.session_state["calculator_result"] = None
if "recommendations"   not in st.session_state:
    st.session_state["recommendations"]   = []
if "planned_days_val"  not in st.session_state:
    st.session_state["planned_days_val"]  = 3
if "tournament_name"   not in st.session_state:
    st.session_state["tournament_name"]   = ""

# ── Single session ID for both form and chat ──────────────
SESSION_ID = "streamlit_main_session"

# ── Page title ────────────────────────────────────────────
st.title("🎾 TennisKhelo — Tournament Planning Assistant")
st.caption("Plan your tournament intelligently before you begin.")
st.divider()

# ── Top Section: Form + Results ───────────────────────────
col1, col2 = st.columns([1, 1])

with col1:
    st.header("🏆 Tournament Details")

    # Tournament Basics
    st.subheader("Tournament Basics")
    tournament_name = st.text_input(
        "Tournament Name",
        placeholder="e.g. Future Profilez League"
    )
    start_date = st.date_input("Start Date")
    tcol1, tcol2 = st.columns(2)
    with tcol1:
        start_time = st.time_input("Daily Start Time", value=time(8, 0))
    with tcol2:
        end_time   = st.time_input("Daily End Time",   value=time(18, 0))

    # calculate daily hours from start/end time
    daily_hours = (
        end_time.hour   + end_time.minute   / 60
    ) - (
        start_time.hour + start_time.minute / 60
    )
    daily_hours = max(1.0, round(daily_hours, 1))
    st.caption(f"📅 Daily playing hours: **{daily_hours} hrs**")

    st.divider()

    # Infrastructure
    st.subheader("Infrastructure")
    icol1, icol2 = st.columns(2)
    with icol1:
        courts     = st.number_input("Number of Courts", min_value=1, value=3)
    with icol2:
        court_type = st.selectbox("Court Type", ["Outdoor", "Indoor"])
    venues         = st.number_input("Number of Venues", min_value=1, value=1)

    st.divider()

    # Event Details
    st.subheader("Event Details")
    event_name = st.text_input(
        "Event Name",
        placeholder="e.g. Men's Open, Women's Singles"
    )
    ecol1, ecol2 = st.columns(2)
    with ecol1:
        event_type = st.selectbox("Format",     ["Knockout"])
        match_type = st.selectbox("Match Type", ["Singles", "Doubles"])
    with ecol2:
        players    = st.number_input("Expected Participants", min_value=2, value=32)

    st.divider()

    # Operational Settings
    st.subheader("Operational Settings")
    ocol1, ocol2 = st.columns(2)
    with ocol1:
        avg_match_duration = st.number_input(
            "Avg Match Duration (mins)", min_value=30, value=90
        )
    with ocol2:
        buffer_time = st.number_input(
            "Buffer Time (mins)", min_value=0, value=15
        )
    planned_days = st.number_input("Planned Days", min_value=1, value=3)

    # ── Calculate button ──────────────────────────────────
    if st.button("🧮 Calculate Tournament Plan", type="primary", use_container_width=True):
        st.session_state["planned_days_val"] = planned_days
        st.session_state["tournament_name"]  = tournament_name

        payload = {
            "session_id":         SESSION_ID,
            "tournament_name":    tournament_name,
            "players":            int(players),
            "courts":             int(courts),
            "daily_hours":        float(daily_hours),
            "avg_match_duration": int(avg_match_duration),
            "planned_days":       int(planned_days),
            "buffer_time":        int(buffer_time)
        }

        try:
            with st.spinner("Calculating your tournament plan..."):
                response = requests.post(
                    "http://127.0.0.1:8000/calculate",
                    json=payload
                )

            if response.status_code == 200:
                data = response.json()

                # save results to session state
                st.session_state["calculator_result"] = data.get("calculator_result", {})
                st.session_state["recommendations"]   = data.get("recommendations",   [])

                st.success("✅ Calculation complete!")

                # ── 🔥 Auto explain from /calculate response ──
                ai_explanation = data.get("ai_explanation", "")

                if ai_explanation:
                    # add system message showing calculate was clicked
                    st.session_state["chat_history"].append({
                        "role":    "user",
                        "content": f"Calculated tournament plan for {tournament_name or 'tournament'} ({int(players)} players, {int(courts)} courts, {int(planned_days)} days)"
                    })
                    # add AI explanation to chat
                    st.session_state["chat_history"].append({
                        "role":              "assistant",
                        "content":           ai_explanation,
                        "calculator_result": data.get("calculator_result"),
                        "recommendations":   data.get("recommendations")
                    })

            else:
                st.warning("Could not process request. Please try again.")

        except requests.exceptions.RequestException:
            st.error("Could not connect to backend. Make sure server is running on port 8000.")

        # rerun to show updated chat
        st.rerun()

# ── Right Column: Results ─────────────────────────────────
with col2:
    if st.session_state["calculator_result"]:
        st.header("📊 Tournament Analysis")

        name = st.session_state.get("tournament_name", "")
        if name:
            st.subheader(f"📋 {name}")

        calc   = st.session_state["calculator_result"]
        p_days = st.session_state["planned_days_val"]

        # ── Metric cards ──────────────────────────────────
        mcol1, mcol2 = st.columns(2)
        with mcol1:
            st.metric(
                label="Total Matches 🎾",
                value=calc.get("total_matches", 0)
            )
            est_days  = calc.get("estimated_days", 0)
            delta_val = round(est_days - p_days, 1)
            st.metric(
                label="Estimated Days 📅",
                value=f"{est_days} days",
                delta=f"{delta_val} days vs plan",
                delta_color="inverse"
            )

        with mcol2:
            st.metric(
                label="Total Playing Hours ⏱️",
                value=f"{calc.get('total_playing_hours', 0)} hrs"
            )
            st.metric(
                label="Matches Per Day 📊",
                value=calc.get("matches_per_day", 0)
            )

        # ── Recommended Courts ────────────────────────────
        rec_courts  = calc.get("recommended_courts", 0)
        cur_courts  = calc.get("courts", 0)
        court_delta = rec_courts - cur_courts
        st.metric(
            label="Recommended Courts 🏟️",
            value=rec_courts,
            delta=f"{court_delta} vs current" if court_delta != 0 else "Same as current",
            delta_color="inverse"
        )

        # ── Risk level banner ─────────────────────────────
        risk_level = calc.get("risk_level", "Unknown")
        risk_map   = {
            "low":        ("risk-low",        "Your plan is well within capacity ✅"),
            "manageable": ("risk-manageable", "Your plan is feasible with some buffer 🔵"),
            "tight":      ("risk-tight",      "Your plan is risky, consider adjustments ⚠️"),
            "high":       ("risk-high",       "Your plan is not feasible, changes needed ❌")
        }
        css_class, subtitle = risk_map.get(
            risk_level.lower(),
            ("risk-high", "Unknown risk level")
        )
        st.markdown(f"""
            <div class="risk-banner {css_class}">
                Risk Level: {risk_level.title()}
                <div style="font-size:16px;font-weight:normal;margin-top:5px;">
                    {subtitle}
                </div>
            </div>
        """, unsafe_allow_html=True)

        # ── Recommendations ───────────────────────────────
        recs = st.session_state.get("recommendations", [])
        if recs:
            st.subheader("💡 Recommendations")
            for rec in recs:
                st.info(rec)

# ── Bottom Section: Chat ──────────────────────────────────
st.divider()
st.header("Ask Your Planning Assistant 🤖")
st.caption("Ask anything about your tournament in natural language.")

# display chat history
for msg in st.session_state["chat_history"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])


# ── Chat input ────────────────────────────────────────────
user_input = st.chat_input("Ask anything about your tournament...")

if user_input:
    # add user message
    st.session_state["chat_history"].append({
        "role":    "user",
        "content": user_input
    })

    with st.spinner("Analyzing your tournament..."):
        try:
            response = requests.post(
                "http://127.0.0.1:8000/chat",
                json={
                    "session_id": SESSION_ID,
                    "question":   user_input
                }
            )

            if response.status_code == 200:
                data     = response.json()
                answer   = data.get("answer",            "")
                calc_res = data.get("calculator_result", None)
                recs     = data.get("recommendations",   [])

                st.session_state["chat_history"].append({
                    "role":              "assistant",
                    "content":           answer,
                    "calculator_result": calc_res,
                    "recommendations":   recs
                })

            else:
                st.session_state["chat_history"].append({
                    "role":    "assistant",
                    "content": "Could not process request. Please try again."
                })

        except requests.exceptions.RequestException:
            st.session_state["chat_history"].append({
                "role":    "assistant",
                "content": "Could not connect to backend. Make sure server is running on port 8000."
            })

    st.rerun()
