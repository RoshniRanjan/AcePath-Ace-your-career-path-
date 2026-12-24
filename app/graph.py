"""The agent workflow (LangGraph).

    extract -> match -> improve ---> END
                    \\-> ask -------/      (improve and ask run in parallel)
"""
import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from . import improver, matcher, questions, skills


class State(TypedDict, total=False):
    resume_lines: list[str]
    jd_lines: list[str]
    resume_skills: dict
    jd_skills: dict
    result: dict
    bullets: list[dict]
    advice: list[dict]
    questions: list[dict]
    warnings: Annotated[list[str], operator.add]


def extract(state: State) -> dict:
    resume, w1 = skills.extract(state["resume_lines"])
    jd, w2 = skills.extract(state["jd_lines"], is_jd=True)
    return {"resume_skills": resume, "jd_skills": jd, "warnings": list(dict.fromkeys(w1 + w2))}


def match(state: State) -> dict:
    result = matcher.match(state["jd_skills"], state["resume_skills"])
    warnings = [] if result["skills"] else ["No skills were found in the job description."]
    return {"result": result, "warnings": warnings}


def improve(state: State) -> dict:
    bullets, warnings = improver.improve(state["resume_lines"])
    return {"bullets": bullets, "advice": improver.gap_advice(state["result"]["skills"]),
            "warnings": warnings}


def ask(state: State) -> dict:
    items, warnings = questions.make_questions(state["result"]["skills"])
    return {"questions": items, "warnings": warnings}


def build():
    graph = StateGraph(State)
    for node in (extract, match, improve, ask):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "match")
    graph.add_edge("match", "improve")
    graph.add_edge("match", "ask")
    graph.add_edge("improve", END)
    graph.add_edge("ask", END)
    return graph.compile()


AGENT = build()


def analyse(resume_lines: list[str], jd_lines: list[str], warnings: list[str] | None = None) -> dict:
    out = AGENT.invoke({"resume_lines": resume_lines, "jd_lines": jd_lines, "warnings": warnings or []})
    return {"score": out["result"]["score"], "skills": out["result"]["skills"],
            "advice": out["advice"], "bullets": out["bullets"],
            "questions": out["questions"], "warnings": out["warnings"]}
