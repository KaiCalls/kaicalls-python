"""Official KaiCalls SDK. Give your code a phone.

Usage::

    from kaicalls import KaiCalls

    kai = KaiCalls(api_key="kc_live_...")
    call = kai.calls.create(agent_id="uuid-abc123", to="+15125551234", context="Ask what time they close today.")
    result = kai.calls.wait(call.id)
    print(result.summary)

Agent tools are in ``kaicalls.langchain``, ``kaicalls.openai_agents``, ``kaicalls.crewai``,
``kaicalls.google_adk`` and ``kaicalls.haystack``. For any other framework, wrap the two
methods of ``PhoneTools``.

Docs: https://www.kaicalls.com/docs/api
"""

from .client import KaiCalls, KaiCallsError, KaiObject, signup
from .a2a import handle_a2a_request
from ._tools import PhoneTools

__all__ = ["KaiCalls", "KaiCallsError", "KaiObject", "signup", "handle_a2a_request", "PhoneTools"]
__version__ = "0.6.0"
