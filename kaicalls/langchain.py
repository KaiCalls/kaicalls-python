"""Phone tools for LangChain and LangGraph agents.

    pip install "kaicalls[langchain]"
"""

from __future__ import annotations

from typing import List, Optional

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field

from . import _tools
from .client import KaiCalls


class _CallBusiness(BaseModel):
    phone_number: str = Field(description=_tools.PHONE_NUMBER_DESCRIPTION)
    question: str = Field(description=_tools.QUESTION_DESCRIPTION)


class _CheckCall(BaseModel):
    call_id: str = Field(description=_tools.CALL_ID_DESCRIPTION)


def phone_tools(
    agent_id: Optional[str] = None,
    api_key: Optional[str] = None,
    client: Optional[KaiCalls] = None,
    wait_timeout: float = 600.0,
) -> List[BaseTool]:
    """Return ``call_business`` and ``check_call`` as LangChain tools.

    ``agent_id`` and ``api_key`` fall back to KAICALLS_AGENT_ID and KAICALLS_API_KEY.
    """
    phone = _tools.PhoneTools(agent_id, api_key, client, wait_timeout)
    return [
        StructuredTool.from_function(
            func=phone.call_business,
            name=_tools.CALL_BUSINESS,
            description=_tools.CALL_BUSINESS_DESCRIPTION,
            args_schema=_CallBusiness,
        ),
        StructuredTool.from_function(
            func=phone.check_call,
            name=_tools.CHECK_CALL,
            description=_tools.CHECK_CALL_DESCRIPTION,
            args_schema=_CheckCall,
        ),
    ]
