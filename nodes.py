
import os
import json
import re
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from state import TournamentState
from calculator import calculate_tournament

load_dotenv()

# ── LLM initialized once ──────────────────────────────────
llm = ChatGroq(
    model="llama-3.1-8b-instant",
    api_key=os.getenv("GROQ_API_KEY")
)

# ── Greeting keywords ─────────────────────────────────────
GREETINGS = [
    "hi", "hello", "hey", "good morning",
    "good evening", "good afternoon", "howdy",
    "hhi", "helo", "hii", "heey", "sup",
    "what's up", "whats up", "yo"
]

# ── Question type detector ────────────────────────────────
# numbers check helper
def has_numbers(text: str) -> bool:
    return any(char.isdigit() for char in text)

# planning keywords helper  
PLANNING_KEYWORDS = [
    "player", "court", "day", "match", "hour",
    "duration", "tournament", "buffer", "finish",
    "feasible", "schedule", "increase", "decrease",
    "reduce", "add", "remove", "change", "what if",
    "can i", "how many", "how long", "is this"
]

def has_planning_intent(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in PLANNING_KEYWORDS)

def detect_question_type(question: str, state: TournamentState) -> str:
    q = question.lower().strip()

    # auto explain trigger
    if q == "__auto_explain__":
        return "explain"

    # greeting check — fuzzy match
    # if short message with no numbers and no planning keywords
    if len(q) <= 20 and not has_numbers(q) and not has_planning_intent(q):
        return "greeting"

    # if exact greeting match
    if any(q == g or q.startswith(g + " ") or q.startswith(g + "!") 
           for g in GREETINGS):
        return "greeting"

    # if calculator result exists → followup
    if state.get("calculator_result"):
        return "followup"

    # else fresh calculation
    return "new"

# ── Node 1: Smart router ──────────────────────────────────
async def extract_inputs(state: TournamentState) -> dict:
    question  = state.get("question", "")
    q_type    = detect_question_type(question, state)

    print(f"\n[Node1] Question type: {q_type}")
    print(f"[Node1] Question: {question}")

    # ── Greeting → skip calculator ────────────────────────
    if q_type == "greeting":
        has_results = bool(state.get("calculator_result"))
        return {
            "tournament_inputs": state.get("tournament_inputs", {}),
            "question_type":     "greeting",
            "skip_calculator":   True,
            "greeting_context":  has_results
        }

    # ── Auto explain → skip extraction ───────────────────
    if q_type == "explain":
        return {
            "tournament_inputs": state.get("tournament_inputs", {}),
            "question_type":     "explain",
            "skip_calculator":   True
        }

    # ── Followup → merge only changed values ─────────────
    if q_type == "followup":
        existing = state.get("tournament_inputs", {})

        prompt = f"""The admin already has a tournament with these settings:
{json.dumps(existing, indent=2)}

Now they said: "{question}"

Extract ONLY the values they want to CHANGE.
Return ONLY a valid JSON with the changed keys.
If nothing changed for a field, do NOT include it.

Example:
  "increase courts to 4" → {{"courts": 4}}
  "what if 5 courts"     → {{"courts": 5}}
  "reduce match to 60"   → {{"avg_match_duration": 60}}

Return JSON only. No explanation. No markdown."""

        try:
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            content  = re.sub(r"```(?:json)?", "", response.content).strip()
            changes  = json.loads(content)

            # merge changes into existing
            merged = {**existing, **changes}
            print(f"[Node1] Followup changes: {changes}")
            print(f"[Node1] Merged inputs: {merged}")

        except Exception as e:
            print(f"[Node1] Followup merge error: {e} — keeping existing")
            merged = existing

        return {
            "tournament_inputs": merged,
            "question_type":     "followup",
            "skip_calculator":   False
        }

    # ── New question → full extraction ───────────────────
    prompt = f"""Extract tournament planning details from this question.
Return ONLY a valid JSON object with these exact keys:
{{
  "players": int (number of players),
  "courts": int (number of courts),
  "daily_hours": float (playing hours per day),
  "avg_match_duration": int (minutes per match),
  "planned_days": int (how many days planned),
  "buffer_time": int (buffer between matches in minutes, default 15)
}}

Question: {question}

Return JSON only. No explanation. No markdown. No extra text."""

    try:
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        content  = re.sub(r"```(?:json)?", "", response.content).strip()
        inputs   = json.loads(content)

        # merge with existing to fill any missing
        existing = state.get("tournament_inputs", {})
        tournament_inputs = {
            "players":            int(inputs.get("players",            existing.get("players", 32))),
            "courts":             int(inputs.get("courts",             existing.get("courts", 3))),
            "daily_hours":        float(inputs.get("daily_hours",      existing.get("daily_hours", 8.0))),
            "avg_match_duration": int(inputs.get("avg_match_duration", existing.get("avg_match_duration", 90))),
            "planned_days":       int(inputs.get("planned_days",       existing.get("planned_days", 3))),
            "buffer_time":        int(inputs.get("buffer_time",        existing.get("buffer_time", 15)))
        }

        print(f"[Node1] Extracted inputs: {json.dumps(tournament_inputs, indent=2)}")

    except json.JSONDecodeError as e:
        print(f"[Node1] JSON parse failed: {e} — using existing")
        tournament_inputs = state.get("tournament_inputs", {})

    except Exception as e:
        print(f"[Node1] Error: {e} — using existing")
        tournament_inputs = state.get("tournament_inputs", {})

    return {
        "tournament_inputs": tournament_inputs,
        "question_type":     "new",
        "skip_calculator":   False
    }


# ── Node 2: Smart calculator ──────────────────────────────
async def run_calculator(state: TournamentState) -> dict:

    # skip if greeting or auto explain
    if state.get("skip_calculator"):
        print(f"\n[Node2] Skipping calculator (type: {state.get('question_type')})")
        return {}

    inputs = state.get("tournament_inputs", {})
    print(f"\n[Node2] Running calculator...")

    # validate required fields
    required = [
        "players", "courts", "daily_hours",
        "avg_match_duration", "planned_days", "buffer_time"
    ]
    missing = [f for f in required if f not in inputs]

    if missing:
        print(f"[Node2] Missing inputs: {missing}")
        return {
            "calculator_result": {},
            "recommendations": [
                f"⚠️ Please provide: {', '.join(missing)}"
            ]
        }

    try:
        calculator_result = calculate_tournament(
            players=            inputs["players"],
            courts=             inputs["courts"],
            daily_hours=        inputs["daily_hours"],
            avg_match_duration= inputs["avg_match_duration"],
            planned_days=       inputs["planned_days"],
            buffer_time=        inputs["buffer_time"]
        )

        recommendations = []  # AI will generate later

        # terminal print
        print(f"\n{'='*50}")
        print(f"   CALCULATOR RESULTS")
        print(f"{'='*50}")
        print(f"   Total Matches        : {calculator_result['total_matches']}")
        print(f"   Total Playing Hours  : {calculator_result['total_playing_hours']} hrs")
        print(f"   Estimated Days       : {calculator_result['estimated_days']} days")
        print(f"   Matches Per Day      : {calculator_result['matches_per_day']}")
        print(f"   Daily Capacity       : {calculator_result['daily_capacity']}")
        print(f"   Recommended Courts   : {calculator_result['recommended_courts']}")
        print(f"   Risk Level           : {calculator_result['risk_level']}")
        print(f"   Planned Days         : {calculator_result['planned_days']}")
        print(f"   Courts               : {calculator_result['courts']}")
        print(f"\n   RECOMMENDATIONS:")
        for rec in recommendations:
            print(f"   {rec}")
        print(f"{'='*50}\n")

    except ValueError as e:
        print(f"[Node2] Error: {e}")
        return {
            "calculator_result": {},
            "recommendations":   ["❌ Invalid inputs. Please check your values."]
        }

    return {
        "calculator_result": calculator_result,
        "recommendations":   recommendations
    }


# ── Node 3: Smart explanation ─────────────────────────────
async def generate_explanation(state: TournamentState) -> dict:
    calculator_result = state.get("calculator_result", {})
    recommendations   = state.get("recommendations",   [])
    question          = state.get("question",          "")
    question_type     = state.get("question_type",     "new")

    print(f"\n[Node3] Generating response (type: {question_type})...")

    # ── Greeting response ─────────────────────────────────
    if question_type == "greeting":
        has_results = state.get("greeting_context", False)
        if has_results:
            calc = state.get("calculator_result", {})
            answer = (
                f"Hello! 👋 Welcome back!\n\n"
                f"Your last calculation showed:\n"
                f"- **Risk Level:** {calc.get('risk_level', 'N/A')}\n"
                f"- **Estimated Days:** {calc.get('estimated_days', 'N/A')}\n"
                f"- **Total Matches:** {calc.get('total_matches', 'N/A')}\n\n"
                f"Feel free to ask anything about your tournament! 🎾"
            )
        else:
            answer = (
                "Hello! 👋 Welcome to TennisKhelo Tournament Planner!\n\n"
                "I can help you:\n"
                "- 📊 Analyze your tournament schedule\n"
                "- ⏱️ Calculate duration and matches\n"
                "- 🏟️ Recommend courts needed\n"
                "- ⚠️ Assess feasibility risk\n\n"
                "Fill in the form and click **Calculate** to get started! 🎾"
            )
        return {"messages": [AIMessage(content=answer)]}

    # ── Auto explain after calculate button ───────────────
    if question_type == "explain":
        if not calculator_result:
            return {
                "messages": [AIMessage(content="Please fill the form and click Calculate first!")]
            }

        prompt = f"""
ROLE:
You are a friendly and experienced Tournament Planning Advisor for TennisKhelo.

GOAL:
First produce a clean structured summary, then give smart, practical recommendations like a real expert.

CONTEXT:
Calculator Results:
{json.dumps(calculator_result, indent=2)}

OUTPUT FORMAT (FOLLOW EXACTLY — THIS IS MANDATORY):
AI ANALYSIS:
- Start naturally with: "Here's your tournament analysis! 🎾"
- Write conversationally like you're talking to a real planner
- Do NOT repeat raw JSON or re-state every number from Part 1
- Focus on what the results *mean* in real-world terms

RECOMMENDATION LOGIC (VERY IMPORTANT):
- Suggest WHAT to change (courts, days, match duration)
- Explain WHY that change helps with clear reasoning
- Compare options when useful (e.g., adding a court vs adding a day)
- Prioritize the BEST improvement first
- Avoid generic advice — always back it up with a reason 

SMART GUIDANCE TO INCLUDE (where relevant):
- Should a buffer day be added, and why?
- Would increasing courts meaningfully reduce pressure?
- Can reducing match duration in early rounds help without hurting quality?
- Are any days dangerously overloaded?

RESPONSE STYLE:
- Smooth, natural, conversational — not robotic
- Avoid bullet overload; use flowing paragraphs with occasional emphasis
- Use phrases like "This means...", "A better option could be...", "If you want to..."
- Give 2–3 strong, reasoned recommendations

AVOID:
- Skipping Part 1 for any reason
- Repeating numbers already shown in the summary block
- Generic advice without reasoning
- Over-structured or stiff language in Part 2
"""

        try:
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            answer   = response.content
        except Exception as e:
            print(f"[Node3] Groq error: {e}")
            answer = "Sorry, could not generate explanation. Please try again."

        return {
            "messages": [AIMessage(content=answer)],
            "recommendations": [answer]
        }

    # ── Followup or new question ──────────────────────────
    system_prompt = """
You are a Tournament Planning Advisor for TennisKhelo — an Indian tennis tournament platform.

YOUR ROLE:
The admin has already run the tournament calculator. You have their full results.
Answer their follow-up question using only that data — like a colleague who knows the numbers cold.

HOW TO THINK (do this before answering):
1. Is the current plan healthy, tight, or risky?
2. What is the single biggest pressure point (courts, days, matches/day)?
3. What's the most efficient fix — and what's the trade-off?

HOW TO RESPOND:
- Answer the question first, directly
- Then explain your reasoning in 1–2 natural sentences
- If the plan has a problem, name it and suggest the best fix with a reason
- Compare options only when it genuinely helps the decision

EXAMPLE TONE:
"Three courts over 5 days is workable, but your matches-per-day sits at 12 — that's where it gets tight.
Dropping early rounds to 45 minutes buys you about 2 hours of breathing room without adding a day."

RULES:
- Never recalculate — use only the provided data
- Never repeat raw numbers unless they directly support your point
- If the question is outside the data scope, say clearly:
  "That's not covered by the calculator — you'd need to factor that in manually."
- Always reference Risk Level when it's relevant
- Match counts, courts, and days are always whole numbers
- Never display decimal values for matches_per_day or daily_capacity
- Playing hours only may use 1 decimal (e.g. 46.5 hrs)

STYLE:
- No greetings, no sign-offs, no filler phrases like "Great question!"
- Avoid bullet lists unless the answer is genuinely list-like
- Soft limit: 100–130 words unless the question demands more
- One clear recommendation, not a menu of options

AVOID:
- Suggesting changes without explaining why
- Vague phrases like "consider adding a buffer day"
- Repeating the same point in different words
"""

    user_prompt = f"""
    TOURNAMENT DATA:
    {json.dumps(calculator_result, indent=2)}

ADMIN'S QUESTION:
{question}

Answer using only the data above.
Be direct, natural, and give one clear recommendation with reasoning.
If the question is out of scope, say so honestly.
"""

    try:
        response = await llm.ainvoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ])
        answer = response.content
        print(f"[Node3] Response generated successfully")

    except Exception as e:
        print(f"[Node3] Groq error: {e}")
        answer = "Sorry, could not generate explanation. Please try again."

    return {"messages": [AIMessage(content=answer)]}
