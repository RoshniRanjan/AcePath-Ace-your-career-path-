"""RAG store: ChromaDB holds the question bank and resume tips and finds the best ones."""
import json
import threading

import chromadb
from chromadb.config import Settings

from . import config
from .embeddings import embed

QUESTIONS = {q["id"]: q for q in json.loads(
    (config.DATA / "question_bank.json").read_text(encoding="utf-8"))}
TIPS = {t["id"]: t["tip"] for t in json.loads(
    (config.DATA / "resume_tips.json").read_text(encoding="utf-8"))}


# "improve" and "ask" run in parallel, so only one of them may build the store.
_lock = threading.Lock()
_store = None


def _collections():
    global _store
    with _lock:
        if _store is None:
            _store = _build()
        return _store


def _build():
    client = chromadb.EphemeralClient(Settings(anonymized_telemetry=False))
    questions = client.get_or_create_collection("questions", metadata={"hnsw:space": "cosine"})
    questions.upsert(ids=list(QUESTIONS),
                     documents=[q["question"] for q in QUESTIONS.values()],
                     embeddings=embed([f"{q['skill']}: {q['question']}" for q in QUESTIONS.values()]),
                     metadatas=[{"skill": q["skill"]} for q in QUESTIONS.values()])
    tips = client.get_or_create_collection("tips", metadata={"hnsw:space": "cosine"})
    tips.upsert(ids=list(TIPS), documents=list(TIPS.values()), embeddings=embed(list(TIPS.values())))
    return questions, tips


def find_questions(skill: str, jd_line: str, k: int = 1) -> list[dict]:
    """Questions on this skill, closest to what the JD line says."""
    if not any(q["skill"] == skill for q in QUESTIONS.values()):
        return []
    result = _collections()[0].query(query_embeddings=embed([f"{skill}: {jd_line}"]),
                                     n_results=k, where={"skill": skill})
    return [QUESTIONS[i] for i in result["ids"][0]]


def find_tips(text: str, k: int = 2) -> list[str]:
    return _collections()[1].query(query_embeddings=embed([text]), n_results=k)["documents"][0]
