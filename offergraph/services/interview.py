from __future__ import annotations

import json

from offergraph.agents.llm import HeuristicLLM, complete_json, get_llm_provider
from offergraph.schemas import InterviewQuestion, MatchScore, NormalizedJob


def _generate_interview_questions_rules(normalized: NormalizedJob, match: MatchScore) -> list[InterviewQuestion]:
    focus_skills = [*match.missing_skills[:3], *match.matched_skills[:3]]
    if not focus_skills:
        focus_skills = normalized.required_skills[:4]

    questions: list[InterviewQuestion] = []
    for index, skill in enumerate(focus_skills[:6]):
        difficulty = "deep" if index < len(match.missing_skills[:3]) else "practical"
        questions.append(
            InterviewQuestion(
                job_id=normalized.job.id,
                skill=skill,
                difficulty=difficulty,
                question=f"Walk through a production scenario where you would use {skill} for {normalized.job.title}.",
                rubric=[
                    "Explains tradeoffs and failure modes.",
                    "Connects answer to a real project or metric.",
                    "Shows ownership beyond implementation details.",
                ],
            )
        )
    return questions


def generate_interview_questions(normalized: NormalizedJob, match: MatchScore) -> list[InterviewQuestion]:
    base = _generate_interview_questions_rules(normalized, match)
    llm = get_llm_provider()
    if isinstance(llm, HeuristicLLM):
        return base

    prompt = {
        "task": "Generate realistic technical interview questions for this candidate and job. Return JSON only.",
        "constraints": [
            "Focus on matched skills and missing skills.",
            "Questions must be practical and senior enough for the job.",
            "Difficulty must be one of: warmup, practical, deep.",
            "Rubrics must be observable criteria.",
        ],
        "job": normalized.model_dump(mode="json"),
        "match_score": match.model_dump(mode="json"),
        "base_questions": [item.model_dump(mode="json") for item in base],
        "schema": {
            "questions": [
                {
                    "question": "string",
                    "skill": "string",
                    "difficulty": "practical",
                    "rubric": ["string"],
                }
            ]
        },
    }
    from pydantic import BaseModel
    class QuestionsResponse(BaseModel):
        questions: list[InterviewQuestion]

    try:
        data = complete_json(
            llm,
            json.dumps(prompt, ensure_ascii=False),
            system="You are a senior technical interviewer. Return valid JSON only.",
            expected_key="questions",
            json_model=QuestionsResponse,
        )
    except ValueError:
        return base
    questions: list[InterviewQuestion] = []
    for item in data.get("questions", []):
        questions.append(
            InterviewQuestion(
                job_id=normalized.job.id,
                question=item.get("question", ""),
                skill=item.get("skill", "general"),
                difficulty=item.get("difficulty", "practical"),
                rubric=item.get("rubric", []),
            )
        )
    return questions[:8] or base
