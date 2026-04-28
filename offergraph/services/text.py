from __future__ import annotations

import re
from collections import Counter


TECH_ALIASES: dict[str, set[str]] = {
    "python": {"python", "py"},
    "typescript": {"typescript", "ts"},
    "javascript": {"javascript", "js"},
    "react": {"react", "next.js", "nextjs"},
    "fastapi": {"fastapi"},
    "langgraph": {"langgraph"},
    "langchain": {"langchain"},
    "postgres": {"postgres", "postgresql"},
    "sql": {"sql"},
    "docker": {"docker", "container"},
    "kubernetes": {"kubernetes", "k8s"},
    "aws": {"aws", "s3", "lambda", "ecs", "eks"},
    "rag": {"rag", "retrieval augmented generation", "retrieval"},
    "llm": {"llm", "large language model"},
    "vector": {"vector", "embedding", "pgvector", "faiss"},
    "evaluation": {"evaluation", "eval", "evals", "benchmark"},
    "observability": {"observability", "tracing", "langsmith"},
    "ci": {"ci", "github actions"},
}


def normalize_token(value: str) -> str:
    return re.sub(r"[^a-z0-9+#.]+", " ", value.lower()).strip()


def extract_skill_mentions(text: str, known_skills: set[str] | None = None) -> list[str]:
    haystack = f" {normalize_token(text)} "
    candidates = set(TECH_ALIASES)
    if known_skills:
        candidates.update(skill.lower() for skill in known_skills)

    found: set[str] = set()
    for canonical in candidates:
        aliases = TECH_ALIASES.get(canonical, {canonical})
        if any(f" {normalize_token(alias)} " in haystack for alias in aliases):
            found.add(canonical)
    return sorted(found)


def top_keywords(text: str, limit: int = 12) -> list[str]:
    stopwords = {
        "and",
        "the",
        "with",
        "for",
        "you",
        "our",
        "are",
        "will",
        "that",
        "this",
        "from",
        "have",
        "work",
        "team",
        "build",
    }
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9+#.]{2,}", text.lower())
    counts = Counter(token for token in tokens if token not in stopwords)
    return [token for token, _ in counts.most_common(limit)]


def sentence_chunks(text: str, limit: int = 8) -> list[str]:
    chunks = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [chunk.strip("- ").strip() for chunk in chunks if chunk.strip()][:limit]
