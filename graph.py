from langgraph.graph import StateGraph, END
from state import TournamentState
from nodes import extract_inputs, run_calculator, generate_explanation


def build_graph():
    builder = StateGraph(TournamentState)

    builder.add_node("extract_inputs",       extract_inputs)
    builder.add_node("run_calculator",       run_calculator)
    builder.add_node("generate_explanation", generate_explanation)

    builder.set_entry_point("extract_inputs")

    builder.add_edge("extract_inputs",       "run_calculator")
    builder.add_edge("run_calculator",       "generate_explanation")
    builder.add_edge("generate_explanation", END)

    return builder.compile()


tournament_bot = build_graph()
print("[Graph] Tournament bot graph built successfully ✅")