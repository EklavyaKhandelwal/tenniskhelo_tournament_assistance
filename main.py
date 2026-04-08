import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage

load_dotenv()

from graph import tournament_bot
from calculator import calculate_tournament

app = FastAPI(title="Tournament Planning Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Session store ─────────────────────────────────────────
sessions:    dict = {}
MAX_HISTORY: int  = 20

# ── Fresh state template ──────────────────────────────────
def fresh_state() -> dict:
    return {
        "messages":          [],
        "question":          "",
        "question_type":     "new",
        "skip_calculator":   False,
        "greeting_context":  False,
        "tournament_inputs": {},
        "calculator_result": {},
        "recommendations":   []
    }

# ── Request models ────────────────────────────────────────
class ChatRequest(BaseModel):
    session_id: str
    question:   str

class DirectCalculateRequest(BaseModel):
    session_id:         str
    tournament_name:    str   = ""
    players:            int
    courts:             int
    daily_hours:        float
    avg_match_duration: int
    planned_days:       int
    buffer_time:        int   = 15

class RefreshRequest(BaseModel):
    session_id: str

# ── Response models ───────────────────────────────────────
class TournamentResponse(BaseModel):
    answer:            str
    session_id:        str
    calculator_result: dict
    recommendations:   list

class CalculateResponse(BaseModel):
    tournament_name:   str
    calculator_result: dict
    recommendations:   list
    ai_explanation:    str    # ← auto explain added

# ── Startup print ─────────────────────────────────────────
@app.on_event("startup")
async def startup():
    print("\n" + "="*50)
    print("   TOURNAMENT PLANNING ASSISTANT — READY")
    print("="*50)
    print("   Docs     : http://127.0.0.1:8000/docs")
    print("   Health   : http://127.0.0.1:8000/health")
    print("   Chat     : POST /chat")
    print("   Calculate: POST /calculate")
    print("="*50 + "\n")

# ── Endpoints ─────────────────────────────────────────────
@app.post("/chat", response_model=TournamentResponse)
async def chat_endpoint(request: ChatRequest):
    print(f"\n[Chat] Session : {request.session_id}")
    print(f"[Chat] Question: {request.question}")

    try:
        # load or create session
        if request.session_id not in sessions:
            sessions[request.session_id] = fresh_state()

        state = sessions[request.session_id]

        # add question to messages
        state["messages"].append(HumanMessage(content=request.question))
        state["question"]          = request.question
        state["question_type"]     = "new"
        state["skip_calculator"]   = False
        state["greeting_context"]  = False

        # trim history
        if len(state["messages"]) > MAX_HISTORY:
            state["messages"] = state["messages"][-MAX_HISTORY:]

        # run graph
        updated_state = await tournament_bot.ainvoke(state)

        # save updated state
        sessions[request.session_id] = updated_state

        # get last message
        last_message = updated_state["messages"][-1]
        answer_text  = (
            last_message.content
            if hasattr(last_message, "content")
            else str(last_message)
        )

        print(f"[Chat] Response generated successfully ✅")

        return TournamentResponse(
            answer=            answer_text,
            session_id=        request.session_id,
            calculator_result= updated_state.get("calculator_result", {}),
            recommendations=   updated_state.get("recommendations",   [])
        )

    except Exception as e:
        print(f"[Chat] Error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to process your question. Please try again."
        )


@app.post("/calculate", response_model=CalculateResponse)
async def calculate_endpoint(request: DirectCalculateRequest):
    print(f"\n[Calculate] Tournament : {request.tournament_name or 'Unnamed'}")
    print(f"[Calculate] Players    : {request.players}")
    print(f"[Calculate] Courts     : {request.courts}")
    print(f"[Calculate] Daily Hrs  : {request.daily_hours}")
    print(f"[Calculate] Match Dur  : {request.avg_match_duration} min")
    print(f"[Calculate] Planned    : {request.planned_days} days")
    print(f"[Calculate] Buffer     : {request.buffer_time} min")

    try:
        # load or create session
        if request.session_id not in sessions:
            sessions[request.session_id] = fresh_state()

        # save inputs into session
        sessions[request.session_id]["tournament_inputs"] = {
            "players":            request.players,
            "courts":             request.courts,
            "daily_hours":        request.daily_hours,
            "avg_match_duration": request.avg_match_duration,
            "planned_days":       request.planned_days,
            "buffer_time":        request.buffer_time
        }

        # run calculation
        result = calculate_tournament(
            players=            request.players,
            courts=             request.courts,
            daily_hours=        request.daily_hours,
            avg_match_duration= request.avg_match_duration,
            planned_days=       request.planned_days,
            buffer_time=        request.buffer_time
        )

        recommendations = []

        # save results into session
        sessions[request.session_id]["calculator_result"] = result
        sessions[request.session_id]["recommendations"]   = recommendations

        print(f"[Calculate] Risk Level : {result['risk_level']}")
        print(f"[Calculate] Est. Days  : {result['estimated_days']}")
        print(f"[Calculate] Rec Courts : {result['recommended_courts']}")
        print(f"[Calculate] Done ✅")

        # ── 🔥 AUTO EXPLAIN in chat ───────────────────────
        # trigger graph with __auto_explain__ question
        print(f"\n[Calculate] Triggering auto explanation in chat...")

        state = sessions[request.session_id]
        state["question"]         = "__auto_explain__"
        state["question_type"]    = "explain"
        state["skip_calculator"]  = True
        state["greeting_context"] = False

        state["messages"].append(
            HumanMessage(content="Please explain my tournament results.")
        )

        # trim history
        if len(state["messages"]) > MAX_HISTORY:
            state["messages"] = state["messages"][-MAX_HISTORY:]

        # run graph for explanation only
        updated_state = await tournament_bot.ainvoke(state)

        # save updated state
        sessions[request.session_id] = updated_state

        # get AI explanation
        last_message   = updated_state["messages"][-1]
        ai_explanation = (
            last_message.content
            if hasattr(last_message, "content")
            else "Calculation complete. Ask me anything about your tournament!"
        )

        print(f"[Calculate] Auto explanation generated ✅")

        return CalculateResponse(
            tournament_name=   request.tournament_name,
            calculator_result= result,
            recommendations=   recommendations,
            ai_explanation=    ai_explanation    # ← returned to Streamlit
        )

    except ValueError as e:
        print(f"[Calculate] Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

    except Exception as e:
        print(f"[Calculate] Error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Calculation failed. Please check your inputs."
        )


@app.post("/refresh")
async def refresh_endpoint(request: RefreshRequest):
    if request.session_id not in sessions:
        raise HTTPException(
            status_code=404,
            detail=f"Session {request.session_id} not found."
        )
    sessions[request.session_id] = fresh_state()
    print(f"[Refresh] Session {request.session_id} refreshed ✅")
    return {
        "status":     "refreshed",
        "session_id": request.session_id
    }


@app.get("/health")
async def health_check():
    return {
        "status":          "ok",
        "active_sessions": len(sessions)
    }
