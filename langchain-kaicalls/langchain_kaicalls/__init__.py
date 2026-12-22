"""KaiCalls phone tools for LangChain and LangGraph agents."""

from __future__ import annotations

from typing import List, Optional

from kaicalls.langchain import phone_tools
from langchain_core.tools import BaseTool, BaseToolkit
from pydantic import SecretStr

__all__ = ["KaiCallsToolkit"]


class KaiCallsToolkit(BaseToolkit):
    """Two tools: ``call_business`` places a call and ``check_call`` reads its result.

    ``agent_id`` and ``api_key`` fall back to KAICALLS_AGENT_ID and KAICALLS_API_KEY.
    ``wait_timeout`` is how many seconds ``call_business`` waits for the call to finish.
    """

    agent_id: Optional[str] = None
    api_key: Optional[SecretStr] = None
    wait_timeout: float = 600.0

    def get_tools(self) -> List[BaseTool]:
        return phone_tools(
            agent_id=self.agent_id,
            api_key=self.api_key.get_secret_value() if self.api_key else None,
            wait_timeout=self.wait_timeout,
        )
