"""Phone tools for Haystack agents.

    pip install "kaicalls[haystack]"
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from haystack.core.serialization import generate_qualified_class_name
from haystack.tools import Tool, Toolset
from haystack.utils import Secret

from . import _tools
from .client import KaiCalls


class KaiCallsToolset(Toolset):
    """Two tools: ``call_business`` places a call and ``check_call`` reads its result.

    ``agent_id`` and ``api_key`` fall back to KAICALLS_AGENT_ID and KAICALLS_API_KEY.
    ``wait_timeout`` is how many seconds ``call_business`` waits for the call to finish.

    The key is read on first use, so a pipeline can be built, saved and loaded without it.
    """

    def __init__(
        self,
        agent_id: Optional[str] = None,
        api_key: Secret = Secret.from_env_var("KAICALLS_API_KEY"),
        wait_timeout: float = 600.0,
        client: Optional[KaiCalls] = None,
    ):
        self.agent_id = agent_id
        self.api_key = api_key
        self.wait_timeout = wait_timeout
        self._client = client
        self._phone: Optional[_tools.PhoneTools] = None
        super().__init__(
            [
                Tool(
                    name=_tools.CALL_BUSINESS,
                    description=_tools.CALL_BUSINESS_DESCRIPTION,
                    parameters=_parameters(
                        phone_number=_tools.PHONE_NUMBER_DESCRIPTION,
                        question=_tools.QUESTION_DESCRIPTION,
                    ),
                    function=self._call_business,
                ),
                Tool(
                    name=_tools.CHECK_CALL,
                    description=_tools.CHECK_CALL_DESCRIPTION,
                    parameters=_parameters(call_id=_tools.CALL_ID_DESCRIPTION),
                    function=self._check_call,
                ),
            ]
        )

    def warm_up(self) -> None:
        """Read the key and the assistant id. A missing one raises here, before any call."""
        if self._phone is None:
            key = None if self._client else self.api_key.resolve_value()
            self._phone = _tools.PhoneTools(self.agent_id, key, self._client, self.wait_timeout)

    def _call_business(self, phone_number: str, question: str) -> str:
        self.warm_up()
        return self._phone.call_business(phone_number, question)

    def _check_call(self, call_id: str) -> str:
        self.warm_up()
        return self._phone.check_call(call_id)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": generate_qualified_class_name(type(self)),
            "data": {
                "agent_id": self.agent_id,
                "api_key": self.api_key.to_dict(),
                "wait_timeout": self.wait_timeout,
            },
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KaiCallsToolset":
        settings = dict(data["data"])
        settings["api_key"] = Secret.from_dict(settings["api_key"])
        return cls(**settings)


def _parameters(**descriptions: str) -> Dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            name: {"type": "string", "description": text} for name, text in descriptions.items()
        },
        "required": list(descriptions),
    }
