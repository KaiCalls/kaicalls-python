import asyncio
import importlib.util
import json
import unittest
from unittest.mock import patch

import requests

from kaicalls import KaiCalls, KaiCallsError
from kaicalls._tools import PhoneTools
from tests.test_client import FakeResponse, FakeSession

ENDED = {"id": "call-1", "status": "ended", "summary": "They close at 6."}
ARGS = {"phone_number": "+15125551234", "question": "What time do you close?"}


def _installed(module):
    return importlib.util.find_spec(module) is not None


class DroppedThenFake(FakeSession):
    """Loses the first ``drops`` requests, the way a timeout does."""

    def __init__(self, responses, drops):
        super().__init__(responses)
        self.drops = drops

    def request(self, method, url, params=None, json=None, headers=None, timeout=None):
        if self.drops:
            self.drops -= 1
            self.requests.append({"method": method, "headers": headers})
            raise requests.Timeout()
        return super().request(method, url, params, json, headers, timeout)


def _client(*responses, drops=0):
    session = DroppedThenFake(responses, drops)
    return KaiCalls(api_key="kc_live_test", session=session), session


class PhoneToolsTests(unittest.TestCase):
    def test_places_the_call_and_returns_the_answer(self):
        client, session = _client(FakeResponse({"id": "call-1", "status": "queued"}, 201), FakeResponse(ENDED))
        text = PhoneTools("agent-1", client=client).call_business(**ARGS)
        self.assertIn("They close at 6.", text)
        self.assertEqual(
            session.requests[0]["json"],
            {"agent_id": "agent-1", "to": "+15125551234", "context": "What time do you close?"},
        )

    def test_retry_after_a_timeout_reuses_the_key(self):
        client, session = _client(
            FakeResponse({"id": "call-1", "status": "queued"}, 201), FakeResponse(ENDED), drops=1
        )
        PhoneTools("agent-1", client=client).call_business(**ARGS)
        keys = [r["headers"].get("Idempotency-Key") for r in session.requests[:2]]
        self.assertTrue(keys[0])
        self.assertEqual(keys[0], keys[1])

    def test_unknown_outcome_tells_the_model_not_to_redial(self):
        client, _ = _client(drops=2)
        self.assertIn("Do not call this business again", PhoneTools("a", client=client).call_business(**ARGS))

    def test_uncertain_server_errors_never_read_as_not_placed(self):
        for status, code in ((502, "outcome_unknown"), (409, "in_progress")):
            client, _ = _client(FakeResponse({"error": {"code": code, "message": "?"}}, status))
            self.assertIn("not known", PhoneTools("a", client=client).call_business(**ARGS))
        client, _ = _client(FakeResponse(None, 504))
        self.assertIn("not known", PhoneTools("a", client=client).call_business(**ARGS))

    def test_placed_call_without_an_id_is_not_called_scheduled(self):
        client, _ = _client(FakeResponse({"id": None, "status": "queued"}, 201))
        self.assertIn("The call was placed", PhoneTools("a", client=client).call_business(**ARGS))

    def test_scheduled_call_is_not_waited_on(self):
        client, session = _client(
            FakeResponse({"id": None, "status": "scheduled", "scheduled_for": "2026-12-23T13:00:00Z"}, 202)
        )
        text = PhoneTools("agent-1", client=client).call_business(**ARGS)
        self.assertIn("2026-12-23T13:00:00Z", text)
        self.assertEqual(len(session.requests), 1)

    def test_second_question_for_the_same_saved_call_is_not_reported_as_saved(self):
        body = {
            "id": None,
            "status": "scheduled",
            "scheduled_for": "2026-12-23T13:00:00Z",
            "already_scheduled": True,
        }
        client, _ = _client(FakeResponse(body, 202))
        text = PhoneTools("agent-1", client=client).call_business(**ARGS)
        self.assertIn("This question was not added", text)
        self.assertIn("2026-12-23T13:00:00Z", text)

    def test_refusal_is_text_but_a_bad_key_raises(self):
        refused = {"error": {"code": "blocked", "message": "This number asked not to be called."}}
        client, _ = _client(FakeResponse(refused, 409))
        self.assertIn("asked not to be called", PhoneTools("a", client=client).call_business(**ARGS))
        client, _ = _client(FakeResponse({"error": {"code": "unauthorized", "message": "Bad key"}}, 401))
        with self.assertRaises(KaiCallsError):
            PhoneTools("a", client=client).call_business(**ARGS)

    def test_bad_number_places_no_call(self):
        client, session = _client()
        self.assertIn("No call was placed", PhoneTools("a", client=client).call_business("555-1234", "Hi"))
        self.assertEqual(session.requests, [])

    def test_long_call_hands_back_an_id_to_check(self):
        going = {"id": "call-1", "status": "in-progress"}
        client, _ = _client(FakeResponse(going, 201), FakeResponse(going), FakeResponse(going), FakeResponse(ENDED))
        phone = PhoneTools("agent-1", client=client, wait_timeout=0)
        self.assertIn("call_id call-1", phone.call_business(**ARGS))
        self.assertIn("not ready yet", phone.check_call("call-1"))
        self.assertIn("They close at 6.", phone.check_call("call-1"))

    def test_reads_the_environment(self):
        env = {"KAICALLS_API_KEY": "kc_live_env", "KAICALLS_AGENT_ID": "agent-env"}
        with patch.dict("os.environ", env, clear=True):
            self.assertEqual(PhoneTools().agent_id, "agent-env")
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(ValueError, "agent_id"):
                PhoneTools(api_key="kc_live_test")


class FrameworkTests(unittest.TestCase):
    def setUp(self):
        self.client, self.session = _client(
            FakeResponse({"id": "call-1", "status": "queued"}, 201), FakeResponse(ENDED)
        )

    @unittest.skipUnless(_installed("langchain_core"), "langchain-core not installed")
    def test_langchain(self):
        from kaicalls.langchain import phone_tools

        call, check = phone_tools("agent-1", client=self.client)
        self.assertEqual([call.name, check.name], ["call_business", "check_call"])
        self.assertEqual(set(call.args), {"phone_number", "question"})
        self.assertIn("They close at 6.", call.invoke(ARGS))

    @unittest.skipUnless(_installed("agents"), "openai-agents not installed")
    def test_openai_agents(self):
        from agents.tool_context import ToolContext
        from kaicalls.openai_agents import phone_tools

        call, check = phone_tools("agent-1", client=self.client, needs_approval=True)
        self.assertEqual([call.name, check.name], ["call_business", "check_call"])
        self.assertTrue(call.needs_approval)
        self.assertFalse(check.needs_approval)
        self.assertIn("E.164", call.params_json_schema["properties"]["phone_number"]["description"])
        args = json.dumps(ARGS)
        context = ToolContext(context=None, tool_name=call.name, tool_call_id="1", tool_arguments=args)
        self.assertIn("They close at 6.", asyncio.run(call.on_invoke_tool(context, args)))

    @unittest.skipUnless(_installed("crewai"), "crewai not installed")
    def test_crewai(self):
        from kaicalls.crewai import phone_tools

        call, check = phone_tools("agent-1", client=self.client)
        self.assertEqual([call.name, check.name], ["call_business", "check_call"])
        self.assertIn("They close at 6.", call.run(**ARGS))
        self.assertFalse(call.cache_function(ARGS, "anything"))


if __name__ == "__main__":
    unittest.main()
