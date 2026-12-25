"""Phone tools for Google Agent Development Kit (ADK) agents.

    pip install "kaicalls[google-adk]"
"""

from __future__ import annotations

import asyncio
from typing import List, Optional

from google.adk.tools import FunctionTool

from . import _tools
from .client import KaiCalls


def phone_tools(
    agent_id: Optional[str] = None,
    api_key: Optional[str] = None,
    client: Optional[KaiCalls] = None,
    wait_timeout: float = 600.0,
    require_confirmation: bool = False,
) -> List[FunctionTool]:
    """Return ``call_business`` and ``check_call`` as ADK tools.

    ``agent_id`` and ``api_key`` fall back to KAICALLS_AGENT_ID and KAICALLS_API_KEY.
    ``require_confirmation=True`` pauses the agent so a person can approve each call first.
    """
    phone = _tools.PhoneTools(agent_id, api_key, client, wait_timeout)

    # ADK runs tools on its event loop, so a call that takes minutes goes to a thread.
    async def call_business(phone_number: str, question: str) -> str:
        return await asyncio.to_thread(phone.call_business, phone_number, question)

    async def check_call(call_id: str) -> str:
        return await asyncio.to_thread(phone.check_call, call_id)

    # ADK reads a tool's description, and its arguments', from the docstring.
    call_business.__doc__ = _doc(
        _tools.CALL_BUSINESS_DESCRIPTION,
        phone_number=_tools.PHONE_NUMBER_DESCRIPTION,
        question=_tools.QUESTION_DESCRIPTION,
    )
    check_call.__doc__ = _doc(_tools.CHECK_CALL_DESCRIPTION, call_id=_tools.CALL_ID_DESCRIPTION)

    return [
        FunctionTool(call_business, require_confirmation=require_confirmation),
        FunctionTool(check_call),
    ]


def _doc(description: str, **args: str) -> str:
    lines = [f"    {name}: {text}" for name, text in args.items()]
    return "\n".join([description, "", "Args:", *lines])
