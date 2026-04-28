from __future__ import annotations

import os
import json
import re
from dataclasses import dataclass
from typing import Any, Protocol

from offergraph.env import load_project_env

load_project_env()


class LLMProvider(Protocol):
    def complete(self, prompt: str, *, system: str = "") -> str:
        ...


@dataclass
class HeuristicLLM:
    """Offline provider used for demos and tests."""

    def complete(self, prompt: str, *, system: str = "") -> str:
        lines = [line.strip() for line in prompt.splitlines() if line.strip()]
        focus = lines[0] if lines else "OfferGraph analysis"
        return f"{focus}\n\nKey recommendation: keep every claim tied to measurable evidence."


@dataclass
class OpenAICompatibleLLM:
    model: str = "qwen3.5-9b"
    base_url: str | None = None
    api_key: str | None = None
    timeout_seconds: float = 90
    max_retries: int = 1
    max_tokens: int = 1200

    def complete(self, prompt: str, *, system: str = "") -> str:
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError("Install openai to use OpenAICompatibleLLM.") from exc

        client = OpenAI(
            api_key=self.api_key or os.getenv("OPENAI_API_KEY"),
            base_url=self.base_url,
            timeout=self.timeout_seconds,
            max_retries=self.max_retries,
        )
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system or "You are a concise career strategy assistant."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=self.max_tokens,
        )
        return response.choices[0].message.content or ""


def parse_json_object(text: str, *, expected_key: str | None = None) -> dict[str, Any]:
    try:
        payload = json.loads(text)
        if isinstance(payload, dict):
            return payload
        if isinstance(payload, list) and expected_key:
            return {expected_key: payload}
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, flags=re.S)
    if match:
        payload = json.loads(match.group(0))
        if isinstance(payload, dict):
            return payload

    array_match = re.search(r"\[.*\]", text, flags=re.S)
    if array_match and expected_key:
        payload = json.loads(array_match.group(0))
        if isinstance(payload, list):
            return {expected_key: payload}

    raise ValueError("LLM response did not contain a JSON object.")


def complete_json(llm: LLMProvider, prompt: str, *, system: str, expected_key: str | None = None) -> dict[str, Any]:
    raw = llm.complete(prompt, system=system)
    try:
        return parse_json_object(raw, expected_key=expected_key)
    except ValueError:
        repair_prompt = (
            "Convert the following model output into one valid JSON object. "
            "Return JSON only, with no markdown and no explanation.\n\n"
            f"{raw}"
        )
        repaired = llm.complete(repair_prompt, system="You repair malformed JSON responses. Return valid JSON only.")
        return parse_json_object(repaired, expected_key=expected_key)


def get_llm_provider() -> LLMProvider:
    load_project_env()
    if os.getenv("OFFERGRAPH_LLM_MODE", "").lower() == "heuristic":
        return HeuristicLLM()
    if os.getenv("OPENAI_API_KEY"):
        return OpenAICompatibleLLM(
            model=os.getenv("OFFERGRAPH_MODEL", "qwen3.5-9b"),
            base_url=os.getenv("OPENAI_BASE_URL"),
            timeout_seconds=float(os.getenv("OFFERGRAPH_LLM_TIMEOUT_SECONDS", "90")),
            max_retries=int(os.getenv("OFFERGRAPH_LLM_MAX_RETRIES", "1")),
            max_tokens=int(os.getenv("OFFERGRAPH_LLM_MAX_TOKENS", "1200")),
        )
    raise RuntimeError("OPENAI_API_KEY is required. Add it to the project .env or set OFFERGRAPH_LLM_MODE=heuristic for tests.")
