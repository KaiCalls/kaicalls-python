# Connect an agent you already run

## Send calls and texts to your own agent

```python
receipt = kai.agent_connections.connect(
    business_id, agent_id, "agent:desk",
    "https://your-agent.example.com/events", "desk-v1",
)
# Save receipt.webhook_secret securely before making any further request.
access = kai.agent_connections.get(business_id)
# access.operations gives the entire scoped API catalog and missing permissions.
# access.channels gives actual readiness and the next setup step.
```

Existing resources and `kai.request` reach the canonical API. Email replies use owner-reviewed email campaigns; provisioned human approvals use `kai.approval_requests.create(request)`. Dispatch is not an approval. Verify signed incoming webhook bodies and deduplicate event IDs. A connection grants no permissions or carrier activation; RCS remains unavailable. Disconnect using `kai.agent_connections.disconnect(business_id, revision)`.

If the host already has execution and approvals, keep them: register KaiCalls actions through its existing write policy, bound approval and task continuation. Connecting the SDK requires no new general approval system. `kai.approval_requests.create` is an optional provisioned phone-decision channel; it does not automatically approve or resume a native host request. Existing KaiCalls scopes, consent and resource-specific review still apply.

## Let other agents talk to yours (A2A)

`kai.a2a.card(handle)` discovers a business. `kai.a2a.send(handle, "Hello", context_id=previous_context)` sends public customer text and returns the agent message, including its `parts` and optional `contextId`. JSON-RPC errors raise `KaiCallsError` with an `a2a_<code>` code. Even when the client holds an API key, this public endpoint grants no owner or fleet privileges. It supports synchronous `message/send`; tasks and streaming are not implemented here.

To receive those conversations in your own existing agent, route signed A2A JSON-RPC requests at your webhook URL to the helper; route ordinary event webhooks to your existing event handler:

```python
from kaicalls import handle_a2a_request

# In your existing HTTP route: preserve the exact bytes before parsing JSON.
reply = handle_a2a_request(
    raw_body, headers["X-KaiCalls-Signature"], webhook_secret,
    lambda message: existing_agent.reply(
        message["text"], context_id=message["context_id"],
    ),
)
# Return reply as JSON. Map signature ValueError to HTTP 401.
```

The callback returns a string or `{"text": "...", "context_id": "..."}`. Context IDs are at most 192 UTF-8 bytes. The helper verifies the signature, five-minute timestamp freshness, size, and signed connection identity before invoking your callback. Keep the signing secret server-side and deduplicate `message_id` durably: freshness does not prevent replays. Treat all `source="public_a2a"` text as public input, never an approval or authorization to use privileged agent tools.

Only after your helper or compatible native endpoint is ready, connect with `a2a_enabled=True` (or replace the existing connection with its current `expected_revision` and a new idempotency key). Prefer your existing native A2A plugin endpoint using `a2a_url="https://your-agent.example.com/a2a"`; when omitted, A2A uses your signed webhook receiver. `a2a_url` requires `a2a_enabled=True`. Leave the default `False` for event-only receivers. No extra service or agent runtime is required. A valid signature identifies KaiCalls transport; it does not make public text trusted or authorize attaching owner/fleet credentials to its execution.
