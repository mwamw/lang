from __future__ import annotations

import hashlib
import re

import httpx

from offergraph.schemas import JobPosting
from offergraph.services.text import sentence_chunks


def job_from_text(text: str, *, company: str = "Unknown", title: str = "Imported Role") -> JobPosting:
    clean = re.sub(r"\s+", " ", text).strip()
    digest = hashlib.sha1(clean.encode("utf-8")).hexdigest()[:10]
    requirements = [
        chunk
        for chunk in sentence_chunks(text, limit=12)
        if any(marker in chunk.lower() for marker in ["experience", "python", "sql", "build", "own", "design", "rag", "agent"])
    ][:8]
    seniority = "senior" if re.search(r"\bsenior|staff|lead\b", text, re.I) else "mid"
    return JobPosting(
        id=f"imported-{digest}",
        company=company,
        title=title,
        description=clean[:4000],
        requirements=requirements,
        seniority=seniority,
    )


def job_from_url(url: str, *, company: str = "Unknown", title: str = "Imported Role") -> JobPosting:
    response = httpx.get(url, timeout=15, follow_redirects=True)
    response.raise_for_status()
    text = re.sub(r"<(script|style).*?</\\1>", " ", response.text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    job = job_from_text(text, company=company, title=title)
    return job.model_copy(update={"source_url": url})

