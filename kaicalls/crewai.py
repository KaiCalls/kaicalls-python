"""Phone tools for CrewAI agents.

    pip install "kaicalls[crewai]"
"""

from __future__ import annotations

from typing import Any, List, Optional, Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field, PrivateAttr

from . import _tools
from .client import KaiCalls


class _CallBusinessInput(BaseModel):
    phone_number: str = Field(description=_tools.PHONE_NUMBER_DESCRIPTION)
    question: str = Field(description=_tools.QUESTION_DESCRIPTION)


class _CheckCallInput(BaseModel):
    call_id: str = Field(description=_tools.CALL_ID_DESCRIPTION)


def _never_cache(_args: Any = None, _result: Any = None) -> bool:
    # CrewAI reuses a tool's last result for the same input. A call's result changes.
    return False


class _PhoneTool(BaseTool):
    _phone: _tools.PhoneTools = PrivateAttr()

    def __init__(self, phone: _tools.PhoneTools, **kwargs: Any):
        super().__init__(cache_function=_never_cache, **kwargs)
        self._phone = phone


class CallBusinessTool(_PhoneTool):
    name: str = _tools.CALL_BUSINESS
    description: str = _tools.CALL_BUSINESS_DESCRIPTION
    args_schema: Type[BaseModel] = _CallBusinessInput

    def _run(self, phone_number: str, question: str) -> str:
        return self._phone.call_business(phone_number, question)


class CheckCallTool(_PhoneTool):
    name: str = _tools.CHECK_CALL
    description: str = _tools.CHECK_CALL_DESCRIPTION
    args_schema: Type[BaseModel] = _CheckCallInput

    def _run(self, call_id: str) -> str:
        return self._phone.check_call(call_id)


def phone_tools(
    agent_id: Optional[str] = None,
    api_key: Optional[str] = None,
    client: Optional[KaiCalls] = None,
    wait_timeout: float = 600.0,
) -> List[BaseTool]:
    """Return ``call_business`` and ``check_call`` as CrewAI tools.

    ``agent_id`` and ``api_key`` fall back to KAICALLS_AGENT_ID and KAICALLS_API_KEY.
    """
    phone = _tools.PhoneTools(agent_id, api_key, client, wait_timeout)
    return [CallBusinessTool(phone), CheckCallTool(phone)]
