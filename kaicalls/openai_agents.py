"""Phone tools for the OpenAI Agents SDK.

    pip install "kaicalls[openai-agents]"
"""

from __future__ import annotations

import asyncio
from typing import Annotated, List, Optional

from agents import FunctionTool, function_tool

from . import _tools
from .client import KaiCalls


def phone_tools(
    agent_id: Optional[str] = None,
    api_key: Optional[str] = None,
    client: Optional[KaiCalls] = None,
    wait_timeout: float = 600.0,
    needs_approval: bool = False,
) -> List[FunctionTool]:
    """Return ``call_business`` and ``check_call`` as OpenAI Agents tools.

    ``agent_id`` and ``api_key`` fall back to KAICALLS_AGENT_ID and KAICALLS_API_KEY.
    ``needs_approval=True`` pauses the run so a person can approve each call first.
    Cancelling a run does not hang up a call that is already going.
    """
    phone = _tools.PhoneTools(agent_id, api_key, client, wait_timeout)

    # failure_error_function=None lets a bad API key raise instead of reaching the model.
    @function_tool(
        name_override=_tools.CALL_BUSINESS,
        description_override=_tools.CALL_BUSINESS_DESCRIPTION,
        needs_approval=needs_approval,
        failure_error_function=None,
    )
    async def call_business(
        phone_number: Annotated[str, _tools.PHONE_NUMBER_DESCRIPTION],
        question: Annotated[str, _tools.QUESTION_DESCRIPTION],
    ) -> str:
        return await asyncio.to_thread(phone.call_business, phone_number, question)

    @function_tool(
        name_override=_tools.CHECK_CALL,
        description_override=_tools.CHECK_CALL_DESCRIPTION,
        failure_error_function=None,
    )
    async def check_call(call_id: Annotated[str, _tools.CALL_ID_DESCRIPTION]) -> str:
        return await asyncio.to_thread(phone.check_call, call_id)

    return [call_business, check_call]
