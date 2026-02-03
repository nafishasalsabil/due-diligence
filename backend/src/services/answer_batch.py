from __future__ import annotations

from typing import Dict, Any, List

from src.storage.memory_store import store  # adjust if your store name differs
from src.services.answer_generator import generate_single_answer  # adjust import to your actual function


def generate_all_answers_and_persist(project_id: str) -> Dict[str, Any]:
    """
    Generate answers for all questions and persist them into the project's stored answers,
    using the same path as generate_single_answer.
    """
    project = store.get_project(project_id)
    if not project:
        raise ValueError(f"project not found: {project_id}")

    questions = sorted(project.questions, key=lambda q: q.order)
    updated: List[str] = []

    for q in questions:
        res = generate_single_answer(project_id=project_id, question_id=q.question_id)
        # IMPORTANT: generate_single_answer must already persist OR return answer object.
        # If it returns an answer object without persisting, we persist explicitly:
        if isinstance(res, dict) and "answer" in res:
            answer_obj = res["answer"]
            store.upsert_answer(project_id, answer_obj)  # adjust method name if needed
        updated.append(q.question_id)

    return {"project_id": project_id, "answers_updated": len(updated)}
