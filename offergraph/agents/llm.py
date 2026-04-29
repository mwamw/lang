from __future__ import annotations

import os
import json
import re
from dataclasses import dataclass
from typing import Any, Protocol, Type, TypeVar

from pydantic import BaseModel
from offergraph.env import load_project_env

load_project_env()

T = TypeVar("T", bound=BaseModel)


class LLMProvider(Protocol):
    def complete(self, prompt: str, *, system: str = "", json_model: Type[BaseModel] | None = None) -> str:
        ...


@dataclass
class HeuristicLLM:
    """Offline provider used for demos and tests."""

    def complete(self, prompt: str, *, system: str = "", json_model: Type[BaseModel] | None = None) -> str:
        lines = [line.strip() for line in prompt.splitlines() if line.strip()]
        focus = lines[0] if lines else "OfferGraph analysis"
        if "JSON" in system or "JSON" in prompt or json_model:
            if "Parse the following candidate profile text" in prompt:
                return '{"name": "张三", "target_roles": ["AI 工程师"], "skills": [{"name": "python", "category": "language", "years": 1, "confidence": 1.0}], "projects": [], "evidence": [], "headline": "foo", "location": "Remote", "years_experience": 1, "constraints": []}'
            if "Parse the following job posting text" in prompt:
                return '{"id": "test", "company": "测试公司", "title": "AI 工程师", "description": "foo", "requirements": ["python"], "nice_to_have": [], "seniority": "mid", "location": "Remote"}'
            return "{}"
        return f"{focus}\n\nKey recommendation: keep every claim tied to measurable evidence."


@dataclass
class OpenAICompatibleLLM:
    model: str = "qwen3.5-9b"
    base_url: str | None = None
    api_key: str | None = None
    timeout_seconds: float = 90
    max_retries: int = 1
    max_tokens: int = 1200

    def complete(self, prompt: str, *, system: str = "", json_model: Type[BaseModel] | None = None) -> str:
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

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system or "You are a concise career strategy assistant."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "max_tokens": self.max_tokens,
        }

        # Use Structured Outputs if a Pydantic model is provided
        if json_model:
            try:
                completion = client.beta.chat.completions.parse(
                    **kwargs,
                    response_format=json_model,
                )
                print("DEBUG .parse() finish reason:", completion.choices[0])
                return completion.choices[0].message.content or ""
            except Exception:
                # Fallback to normal completion if .parse fails
                if "json" not in (system + prompt).lower():
                    kwargs["messages"][1]["content"] += "\n\nReturn the output in valid JSON format."

        try:
            print("DEBUG kwargs keys before create:", kwargs.keys())
            print("DEBUG kwargs messages lengths:", [len(m.get("content", "")) for m in kwargs.get("messages", [])])
            if "response_format" in kwargs:
                print("DEBUG response_format in kwargs! Mutated!")
                del kwargs["response_format"]
                
            response = client.chat.completions.create(**kwargs)
            print("DEBUG .create() response keys:", response.choices[0].message)
            content = response.choices[0].message.content
            print("DEBUG .create() finish reason:", response.choices[0].finish_reason)
            print("DEBUG .create() returned content length:", len(content) if content else "None")
            return content or ""
        except Exception as e:
            print("DEBUG .create() threw Exception:", repr(e))
            return ""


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
        try:
            payload = json.loads(match.group(0))
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            pass

    array_match = re.search(r"\[.*\]", text, flags=re.S)
    if array_match and expected_key:
        try:
            payload = json.loads(array_match.group(0))
            if isinstance(payload, list):
                return {expected_key: payload}
        except json.JSONDecodeError:
            pass

    raise ValueError(f"LLM response did not contain a valid JSON object. Raw text: {text[:100]}...")


def complete_json(
    llm: LLMProvider,
    prompt: str,
    *,
    system: str,
    expected_key: str | None = None,
    json_model: Type[BaseModel] | None = None,
) -> dict[str, Any]:
    raw = llm.complete(prompt, system=system, json_model=json_model)
    try:
        return parse_json_object(raw, expected_key=expected_key)
    except ValueError:
        if json_model:
            # If we already tried with json_model and it failed parsing, it's a structural issue
            # but Structured Outputs should prevent this.
            raise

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
