from typing import TypedDict, Annotated, Optional
from langgraph.graph.message import add_messages


class TournamentState(TypedDict):

    # full chat history
    messages: Annotated[list, add_messages]

    # current admin question
    question: Optional[str]

    # type of question detected
    # values: "greeting", "explain", "followup", "new"
    question_type: Optional[str]

    # flag to skip calculator node
    # True for greetings and auto explain
    skip_calculator: Optional[bool]

    # True if greeting has existing results context
    greeting_context: Optional[bool]

    # extracted inputs from natural language
    # keys: players, courts, daily_hours,
    #       avg_match_duration, planned_days, buffer_time
    tournament_inputs: dict[str, any]

    # output from calculator engine
    # keys: total_matches, total_playing_hours,
    #       estimated_days, matches_per_day,
    #       daily_capacity, recommended_courts,
    #       risk_level, planned_days, courts
    calculator_result: dict[str, any]

    # list of suggestion strings from get_recommendations
    recommendations: list[str]