"""The phone tools shared by the LangChain, OpenAI Agents and CrewAI modules."""

from __future__ import annotations

import os
import re
import uuid
from typing import Any, Optional

import requests

from .client import KaiCalls, KaiCallsError

CALL_BUSINESS = "call_business"
CALL_BUSINESS_DESCRIPTION = (
    "Phone a business in the US or Canada and ask it something. Kai places a real call, "
    "talks to whoever picks up, and this returns what they said. Use it when the answer "
    "is only available by phone: stock, prices, opening hours, availability, order status. "
    "It can take several minutes. Call each business once per question."
)
PHONE_NUMBER_DESCRIPTION = "The business's phone number in E.164 format, like +15125551234."
QUESTION_DESCRIPTION = (
    "What Kai should ask or do on the call, with every detail he needs: names, dates, "
    "sizes, order numbers. He knows nothing beyond this text."
)

CHECK_CALL = "check_call"
CHECK_CALL_DESCRIPTION = (
    "Get the result of a call that call_business said was still going. Never places a call."
)
CALL_ID_DESCRIPTION = "The call id that call_business returned."

_MAY_HAVE_DIALED = {"outcome_unknown", "in_progress", "intent_expired"}
_OUTCOME_UNKNOWN = (
    "It is not known whether the call was placed. Do not call this business again until "
    "someone checks the KaiCalls dashboard."
)

_E164 = re.compile(r"^\+[1-9]\d{7,14}$")


class PhoneTools:
    """Two plain functions an agent can use. Each returns text for the model to read."""

    def __init__(
        self,
        agent_id: Optional[str] = None,
        api_key: Optional[str] = None,
        client: Optional[KaiCalls] = None,
        wait_timeout: float = 600.0,
    ):
        self.agent_id = agent_id or os.environ.get("KAICALLS_AGENT_ID")
        if not self.agent_id:
            raise ValueError("KaiCalls: pass agent_id or set KAICALLS_AGENT_ID")
        self.client = client or KaiCalls(api_key=api_key or os.environ.get("KAICALLS_API_KEY", ""))
        self.wait_timeout = wait_timeout

    def call_business(self, phone_number: str, question: str) -> str:
        if not _E164.match(phone_number):
            return f"No call was placed. {phone_number} is not in E.164 format, like +15125551234."
        # One key per tool call, so the retry below can never dial twice.
        key = str(uuid.uuid4())
        try:
            try:
                call = self._create(phone_number, question, key)
            except (requests.ConnectionError, requests.Timeout):
                call = self._create(phone_number, question, key)
        except (requests.ConnectionError, requests.Timeout):
            return _OUTCOME_UNKNOWN
        except KaiCallsError as err:
            if err.status in (401, 403):
                raise  # A bad key or missing scope is for the developer, not the model.
            if err.code in _MAY_HAVE_DIALED or (err.status >= 500 and err.code != "call_failed"):
                return _OUTCOME_UNKNOWN
            return f"Kai did not get this call through ({err.code}): {err}"

        if not call.id and not call.scheduled_for:
            return (
                "The call was placed but has no id to check. Do not call this business "
                "again. Its result is in the KaiCalls dashboard."
            )
        if call.already_scheduled:
            return (
                "This question was not added. The business is outside calling hours, and an "
                f"earlier call to it is already saved for {call.scheduled_for}. Ask this "
                "question again after that call."
            )
        if not call.id:
            return (
                f"The business is outside calling hours. The call is saved and goes out at "
                f"{call.scheduled_for}. Do not place it again."
            )
        try:
            return _describe(self.client.calls.wait(call.id, timeout=self.wait_timeout))
        except (KaiCallsError, requests.RequestException):
            return _still_going(call.id)

    def check_call(self, call_id: str) -> str:
        try:
            call = self.client.calls.wait(call_id, timeout=min(30.0, self.wait_timeout))
        except KaiCallsError as err:
            if err.code == "wait_timeout":
                return _still_going(call_id)
            if err.status == 401:
                raise
            return f"Could not read call {call_id} ({err.code}): {err}"
        except requests.RequestException:
            return f"KaiCalls did not answer. Check call {call_id} again in a moment."
        return _describe(call)

    def _create(self, phone_number: str, question: str, key: str) -> Any:
        return self.client.calls.create(
            agent_id=self.agent_id, to=phone_number, context=question, idempotency_key=key
        )


def _still_going(call_id: str) -> str:
    return (
        f"The call was placed and its result is not ready yet. Use {CHECK_CALL} with "
        f"call_id {call_id}. Do not call the business again."
    )


def _describe(call: Any) -> str:
    if call.summary:
        return f"{call.summary}\n\n(call_id {call.id}, status {call.status})"
    return (
        f"The call ended with no summary (status {call.status}, call_id {call.id}). "
        "Nobody picked up, or it ended before Kai got an answer."
    )
