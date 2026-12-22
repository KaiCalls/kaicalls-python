import hashlib
import hmac
import json
import time
import unittest
from unittest.mock import Mock

from kaicalls import KaiCalls, KaiCallsError, handle_a2a_request
from test_client import FakeResponse, FakeSession

SECRET = "receiver-secret"
BUSINESS = "11111111-1111-4111-8111-111111111111"
CONNECTION = "22222222-2222-4222-8222-222222222222"


def request():
    return {"jsonrpc": "2.0", "id": "request-1", "method": "message/send", "params": {
        "message": {"kind": "message", "role": "user", "messageId": "message-1",
                    "contextId": "context-1", "parts": [{"kind": "text", "text": "Book a call"}]},
        "metadata": {"source": "public_a2a", "business_id": BUSINESS,
                     "connection_id": CONNECTION, "connection_revision": 2}}}


def signature(raw, timestamp=None):
    timestamp = str(int(time.time()) if timestamp is None else timestamp)
    digest = hmac.new(SECRET.encode(), timestamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    return "t=" + timestamp + ",v1=" + digest


def invoke(body, handler):
    raw = json.dumps(body).encode()
    return handle_a2a_request(raw, signature(raw), SECRET, handler)


class A2ATests(unittest.TestCase):
    def test_public_resource_request_shapes(self):
        result = {"kind": "message", "role": "agent", "messageId": "reply", "parts": [{"kind": "text", "text": "Hello back"}], "contextId": "next"}
        session = FakeSession([FakeResponse({"name": "Desk"}), FakeResponse({"jsonrpc": "2.0", "id": "message", "result": result}), FakeResponse({})])
        kai = KaiCalls("kc_live_test", session=session)
        self.assertEqual(kai.a2a.card("business").name, "Desk")
        answer = kai.a2a.send("business", "Hello", context_id="context", message_id="message")
        self.assertEqual(answer.contextId, "next")
        self.assertEqual(answer.parts[0].text, "Hello back")
        rpc = session.requests[1]
        self.assertEqual(rpc["params"], {"handle": "business"})
        self.assertEqual(rpc["json"]["method"], "message/send")
        self.assertEqual(rpc["json"]["params"]["message"]["contextId"], "context")
        self.assertEqual(rpc["json"]["params"]["message"]["messageId"], "message")
        kai.agent_connections.connect(BUSINESS, BUSINESS, "desk", "https://example.com/events", "retry", a2a_enabled=True,
                                      a2a_url="https://example.com/native-a2a")
        self.assertTrue(session.requests[2]["json"]["a2a_enabled"])
        self.assertEqual(session.requests[2]["json"]["a2a_url"], "https://example.com/native-a2a")
        with self.assertRaises(ValueError):
            kai.agent_connections.connect(BUSINESS, BUSINESS, "desk", "https://example.com/events", "retry",
                                          a2a_url="https://example.com/native-a2a")

    def test_client_rpc_errors_and_malformed_responses(self):
        valid_result = {"kind": "message", "role": "agent", "messageId": "reply", "parts": [{"kind": "text", "text": "hello"}]}
        for body, code in [
            ({"jsonrpc": "2.0", "id": "message", "error": {"code": -32602, "message": "Bad params"}}, "a2a_-32602"),
            ({"jsonrpc": "2.0", "id": "other", "result": valid_result}, "invalid_a2a_response"),
            ({"jsonrpc": "2.0", "id": "message", "error": {"code": True, "message": "bad"}}, "invalid_a2a_response"),
            ({"jsonrpc": "2.0", "id": "message", "result": {**valid_result, "parts": []}}, "invalid_a2a_response"),
            ({"jsonrpc": "2.0", "id": "message", "result": {**valid_result, "contextId": "界" * 171}}, "invalid_a2a_response"),
            ({"jsonrpc": "2.0", "id": "message", "result": {**valid_result, "role": "user"}}, "invalid_a2a_response"),
            ([], "invalid_a2a_response"),
        ]:
            with self.subTest(body=body):
                kai = KaiCalls("key", session=FakeSession([FakeResponse(body)]))
                with self.assertRaises(KaiCallsError) as caught:
                    kai.a2a.send("business", "hello", message_id="message")
                self.assertEqual(caught.exception.status, 200)
                self.assertEqual(caught.exception.code, code)
                self.assertEqual(caught.exception.body, body)

    def test_client_validates_request_before_http(self):
        session = FakeSession([])
        kai = KaiCalls("key", session=session)
        for handle, text, context, message in [("", "hello", None, None), ("biz", " ", None, None),
                ("biz", "x" * 4001, None, None), ("biz", "hello", "界" * 171, None),
                ("biz", "hello", None, "界" * 67)]:
            with self.assertRaises(KaiCallsError):
                kai.a2a.send(handle, text, context_id=context, message_id=message)
        self.assertEqual(session.requests, [])

    def test_signed_request_invokes_existing_callback_and_preserves_context(self):
        handler = Mock(return_value="Hello back")
        reply = invoke(request(), handler)
        handler.assert_called_once_with({"text": "Book a call", "context_id": "context-1",
            "message_id": "message-1", "source": "public_a2a", "business_id": BUSINESS,
            "connection_id": CONNECTION, "connection_revision": 2})
        self.assertEqual(reply["id"], "request-1")
        self.assertEqual(reply["result"]["role"], "agent")
        self.assertEqual(reply["result"]["kind"], "message")
        self.assertEqual(reply["result"]["contextId"], "context-1")

    def test_handler_can_return_new_context(self):
        reply = invoke(request(), lambda _: {"text": "Done", "context_id": "new"})
        self.assertEqual(reply["result"]["contextId"], "new")
        body = request()
        body["params"]["message"]["messageId"] = "m" * 200
        self.assertIn("result", invoke(body, lambda _: "Accepted"))

    def test_invalid_auth_never_invokes_callback(self):
        raw = json.dumps(request()).encode()
        handler = Mock()
        for body, signed in [(raw + b" ", signature(raw)), (raw, signature(raw, int(time.time()) - 301)),
                             (raw, signature(raw, int(time.time()) + 301)), (raw, "garbage")]:
            with self.subTest(signature=signed):
                with self.assertRaises(ValueError):
                    handle_a2a_request(body, signed, SECRET, handler)
        handler.assert_not_called()

    def test_size_and_utf8_limits_before_callback(self):
        handler = Mock()
        raw = b"x" * 65537
        with self.assertRaises(ValueError):
            handle_a2a_request(raw, signature(raw), SECRET, handler)
        for raw in [b"{", b"\xff"]:
            self.assertEqual(handle_a2a_request(raw, signature(raw), SECRET, handler)["error"]["code"], -32700)
        handler.assert_not_called()

    def test_invalid_public_envelopes_never_invoke_callback(self):
        handler = Mock()
        for edit in [lambda b: b.update(method="tasks/get"),
                     lambda b: b["params"]["message"].update(role="agent"),
                     lambda b: b["params"]["message"].update(parts=[]),
                     lambda b: b["params"]["message"].update(contextId="界" * 65),
                     lambda b: b["params"]["message"].update(contextId="\ud800"),
                     lambda b: b["params"]["metadata"].update(source="owner"),
                     lambda b: b["params"]["metadata"].update(business_id="bad"),
                     lambda b: b["params"]["metadata"].update(business_id="00000000-0000-0000-0000-000000000000"),
                     lambda b: b["params"]["metadata"].update(connection_id="11111111-1111-4111-7111-111111111111"),
                     lambda b: b["params"]["metadata"].update(connection_id="bad"),
                     lambda b: b["params"]["metadata"].update(connection_revision=True)]:
            body = request()
            edit(body)
            self.assertIn("error", invoke(body, handler))
        handler.assert_not_called()

    def test_errors_keep_request_id_and_hide_callback_details(self):
        for result in [None, {}, {"text": ""}, {"text": "界" * 5334}, {"text": "yes", "context_id": "界" * 65}]:
            response = invoke(request(), Mock(return_value=result))
            self.assertEqual(response["id"], "request-1")
            self.assertEqual(response["error"]["code"], -32603)
        response = invoke(request(), Mock(side_effect=RuntimeError("private credential")))
        self.assertNotIn("private", json.dumps(response))
        self.assertEqual(response["id"], "request-1")


if __name__ == "__main__":
    unittest.main()
