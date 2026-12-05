"""LLM access layer.

Two implementations share one tiny protocol:

* ``OpenAICompatibleLLM`` – talks to DeepSeek / Qwen / Moonshot / vLLM through
  the OpenAI chat-completions contract using plain ``httpx`` (no vendor SDK),
  and turns "please return JSON" into a validated Pydantic object with a
  bounded repair loop.
* ``ScriptedLLM`` – deterministic fixture player used by the offline demo and
  the test suite, so the whole graph can be exercised without an API key.

Structured output is implemented with JSON mode + validation + retry instead of
provider-specific function calling: it works on any OpenAI-compatible gateway.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar, runtime_checkable

import httpx
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """The model could not produce a usable answer after all repair attempts."""


@dataclass
class Usage:
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0

    def add(self, usage: dict[str, Any] | None) -> None:
        if not usage:
            return
        self.calls += 1
        self.prompt_tokens += int(usage.get("prompt_tokens") or 0)
        self.completion_tokens += int(usage.get("completion_tokens") or 0)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@runtime_checkable
class LLMClient(Protocol):
    def structured(
        self,
        *,
        schema: type[T],
        system: str,
        user: str,
    ) -> T: ...

    def text(self, *, system: str, user: str) -> str: ...


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
_FENCE_RE = re.compile(r"```(?:json|JSON)?\s*(.*?)```", re.DOTALL)


def extract_json_object(raw: str) -> str:
    """Pull the first complete JSON object/array out of a noisy completion."""
    text = (raw or "").strip()
    if not text:
        raise ValueError("模型返回为空")

    fenced = _FENCE_RE.search(text)
    if fenced:
        text = fenced.group(1).strip()

    try:
        json.loads(text)
        return text
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char not in "{[":
            continue
        try:
            _, end = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        return text[index : index + end]
    return text


def _schema_brief(schema: type[BaseModel]) -> str:
    schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
    if len(schema_json) > 6000:
        schema_json = schema_json[:6000] + "...(truncated)"
    return schema_json


# --------------------------------------------------------------------------- #
# Real provider
# --------------------------------------------------------------------------- #
@dataclass
class OpenAICompatibleLLM:
    api_key: str
    base_url: str = "https://api.deepseek.com/v1"
    model: str = "deepseek-chat"
    temperature: float = 0.2
    timeout_s: float = 120.0
    max_repairs: int = 2
    usage: Usage = field(default_factory=Usage)
    _client: httpx.Client | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        if not self.api_key:
            raise LLMError("缺少 LLM_API_KEY（或 DEEPSEEK_API_KEY）")
        self.base_url = self.base_url.rstrip("/")

    # -- plumbing ---------------------------------------------------------- #
    @property
    def endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                timeout=httpx.Timeout(self.timeout_s, connect=15.0),
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def __enter__(self) -> "OpenAICompatibleLLM":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _chat(self, messages: list[dict[str, str]], *, json_mode: bool) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        response = self._post(payload)
        if response.status_code == 400 and json_mode:
            # Some OpenAI-compatible gateways do not implement response_format.
            log.warning("provider rejected json_object mode, retrying without it")
            payload.pop("response_format", None)
            response = self._post(payload)

        if response.status_code >= 400:
            raise LLMError(
                f"LLM HTTP {response.status_code}: {response.text[:500]}"
            )

        try:
            data = response.json()
            message = data["choices"][0]["message"]
            content = message.get("content") or ""
        except (ValueError, KeyError, IndexError) as exc:
            raise LLMError(f"无法解析 LLM 响应: {response.text[:500]}") from exc

        self.usage.add(data.get("usage"))
        if not str(content).strip():
            raise LLMError("LLM 返回了空内容")
        return str(content)

    def _post(self, payload: dict[str, Any]) -> httpx.Response:
        try:
            return self._http().post(self.endpoint, json=payload)
        except httpx.HTTPError as exc:
            raise LLMError(f"调用 LLM 失败: {type(exc).__name__}: {exc}") from exc

    # -- public API -------------------------------------------------------- #
    def structured(self, *, schema: type[T], system: str, user: str) -> T:
        messages: list[dict[str, str]] = [
            {
                "role": "system",
                "content": (
                    f"{system}\n\n"
                    "【输出约束】只输出一个 JSON 对象，不要 Markdown 代码块，不要任何解释文字。\n"
                    "JSON 必须严格满足以下 JSON Schema（字段名、类型、枚举值必须一致）：\n"
                    f"{_schema_brief(schema)}"
                ),
            },
            {"role": "user", "content": user},
        ]

        last_error: Exception | None = None
        for attempt in range(self.max_repairs + 1):
            raw = self._chat(messages, json_mode=True)
            try:
                payload = json.loads(extract_json_object(raw))
                return schema.model_validate(payload)
            except (ValueError, ValidationError) as exc:
                last_error = exc
                log.warning(
                    "%s 输出校验失败（第 %s 次）: %s",
                    schema.__name__,
                    attempt + 1,
                    str(exc)[:300],
                )
                if attempt >= self.max_repairs:
                    break
                messages.extend(
                    [
                        {"role": "assistant", "content": raw},
                        {
                            "role": "user",
                            "content": (
                                "上面的 JSON 未通过校验，错误如下：\n"
                                f"{str(exc)[:1500]}\n\n"
                                "请只输出修正后的完整 JSON 对象，字段与 JSON Schema 完全一致。"
                            ),
                        },
                    ]
                )

        raise LLMError(f"{schema.__name__} 结构化输出失败: {last_error}")

    def text(self, *, system: str, user: str) -> str:
        return self._chat(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            json_mode=False,
        )


# --------------------------------------------------------------------------- #
# Deterministic stub
# --------------------------------------------------------------------------- #
class ScriptedLLM:
    """Replays fixtures keyed by schema name.

    A fixture may be a model/dict, a list (consumed in order, last one repeats)
    or a callable receiving the user prompt. This makes the revision loop
    testable: ``"ReviewFeedback": [revise_fixture, pass_fixture]``.
    """

    def __init__(self, script: dict[str, Any]) -> None:
        self._script = dict(script)
        self._calls: dict[str, int] = {}
        self.calls: list[dict[str, str]] = []

    def _next_value(self, schema: type[BaseModel], user: str) -> Any:
        name = schema.__name__
        if name not in self._script:
            raise LLMError(f"ScriptedLLM 缺少 {name} 的固定响应")
        value = self._script[name]
        index = self._calls.get(name, 0)
        self._calls[name] = index + 1
        if isinstance(value, list):
            value = value[min(index, len(value) - 1)] if value else {}
        if callable(value):
            value = value(user)
        return value

    def structured(self, *, schema: type[T], system: str, user: str) -> T:
        self.calls.append({"schema": schema.__name__, "chars": str(len(user))})
        value = self._next_value(schema, user)
        if isinstance(value, BaseModel):
            value = value.model_dump()
        return schema.model_validate(value)

    def text(self, *, system: str, user: str) -> str:
        return "ok"

    def close(self) -> None:  # symmetry with the real client
        return None