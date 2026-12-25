<p align="center">
  <a href="https://www.kaicalls.com/docs/api?utm_source=pypi&utm_medium=readme">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/KaiCalls/kaicalls-python/main/assets/hero-dark.webp">
      <img src="https://raw.githubusercontent.com/KaiCalls/kaicalls-python/main/assets/hero-light.webp" alt="KaiCalls. Give your code a phone. Kai calls the business, asks your question, and your app gets the answer back. pip install kaicalls" width="100%">
    </picture>
  </a>
</p>

<p align="center">
  <a href="https://pypi.org/project/kaicalls/"><img src="https://img.shields.io/pypi/v/kaicalls?style=flat-square&color=2563EB&label=pypi" alt="PyPI version"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-111827?style=flat-square" alt="Python 3.9 or newer">
  <img src="https://img.shields.io/badge/dependencies-1-111827?style=flat-square" alt="One dependency">
  <img src="https://img.shields.io/badge/license-MIT-111827?style=flat-square" alt="MIT license">
</p>

<p align="center">
  <b><a href="https://www.kaicalls.com/docs/api/quickstart?utm_source=pypi&utm_medium=readme">Quickstart</a></b> ·
  <b><a href="https://www.kaicalls.com/docs/api?utm_source=pypi&utm_medium=readme">API docs</a></b> ·
  <b><a href="https://www.kaicalls.com/dashboard/settings/api-keys?utm_source=pypi&utm_medium=readme">Get a key</a></b> ·
  <b><a href="https://github.com/KaiCalls/kaicalls-python">GitHub</a></b>
</p>

Your app can write, search and book. Now it can call. Tell Kai who to phone and what to ask. He makes the call, talks to whoever picks up, and hands you a written summary and a recording.

Ready-made tools for **LangChain**, the **OpenAI Agents SDK**, **CrewAI**, **Google ADK** and **Haystack** are [included](#give-your-agent-a-phone).

Kai can answer a business's phone line too. That needs a phone number, and the [API docs](https://www.kaicalls.com/docs/api?utm_source=pypi&utm_medium=readme) show how to add one.

## See it work

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/KaiCalls/kaicalls-python/main/assets/demo-dark.webp">
    <img src="https://raw.githubusercontent.com/KaiCalls/kaicalls-python/main/assets/demo-light.webp" alt="Two calls to the SDK: kai.calls.create asks a Toyota dealer the price of a synthetic oil change for a 2021 RAV4, and kai.calls.wait returns the answer after 81 seconds on the line: $89.95 plus tax, appointments recommended, same-day available." width="88%">
  </picture>
</p>

<p align="center"><sub>The answer is from a real call Kai made to a Toyota dealer.</sub></p>

## Make your first call

```bash
pip install kaicalls
```

You start with **$5 of call credit and no card**. That's about 22 minutes at 22 cents a minute, billed by the second. When it runs out, add $10 at a time. There's no monthly plan to buy.

Save this as `first_call.py` and run `python first_call.py`. It creates your account, emails you a code, and places a call.

```python
from kaicalls import KaiCalls, signup

details = dict(
    business_name="Acme Plumbing",
    email="you@example.com",  # a real inbox: your code goes here
    api_key_scopes=["calls:write", "calls:read", "agents:read"],
)

# 1. Kai emails you a six-digit code.
challenge = signup(**details)

# 2. Send the code back and get your key. It's shown once, so save it.
account = signup(
    **details,
    otp_code=input("Code from your email: "),
    challenge_id=challenge.challenge_id,
)
print("Save these:", account.api_key, account.agent_id)

# 3. Kai makes the call.
kai = KaiCalls(api_key=account.api_key)
call = kai.calls.create(
    agent_id=account.agent_id,
    to="+15125551234",  # a business in the US or Canada
    context="Ask what time they close today.",
)

if call.id:
    print(kai.calls.wait(call.id).summary)  # None if nobody picked up
else:
    print("Scheduled for", call.scheduled_for)
```

Kai calls businesses from 8am to 9pm their time. Run this at night and the call is saved for the next open window: `call.id` is `None` and `scheduled_for` tells you when it goes out. A call with no `context` isn't saved. It's refused with the code `blocked`.

Already have an account? [Create a key](https://www.kaicalls.com/dashboard/settings/api-keys?utm_source=pypi&utm_medium=readme) and start at step 3.

## Give your agent a phone

Each framework gets the same two tools. `call_business` phones a business and returns what they said. `check_call` picks up the result of a long call. Set `KAICALLS_API_KEY` and `KAICALLS_AGENT_ID` first. The key needs `calls:write` and `calls:read`.

The tools need Python 3.10 or newer. The examples below also need an `OPENAI_API_KEY`, or a `GOOGLE_API_KEY` for Google ADK.

**LangChain and LangGraph**

```bash
pip install "kaicalls[langchain]" "langchain[openai]"
```

```python
from langchain.agents import create_agent
from kaicalls.langchain import phone_tools

agent = create_agent("openai:gpt-6-luna", tools=phone_tools())
result = agent.invoke({"messages": [
    {"role": "user", "content": "Call +15125551234 and ask if they have a 50-gallon gas water heater in stock."}
]})
print(result["messages"][-1].content)
```

**OpenAI Agents SDK**

```bash
pip install "kaicalls[openai-agents]"
```

```python
from agents import Agent, Runner
from kaicalls.openai_agents import phone_tools

agent = Agent(name="Buyer", tools=phone_tools())
result = Runner.run_sync(agent, "Call +15125551234 and ask what a tire rotation costs.")
print(result.final_output)
```

**CrewAI**

```bash
pip install "kaicalls[crewai]"
```

```python
from crewai import Agent
from kaicalls.crewai import phone_tools

buyer = Agent(
    role="Buyer",
    goal="Get prices from local shops",
    backstory="You phone shops and write down what they say.",
    tools=phone_tools(),
)
print(buyer.kickoff("Call +15125551234 and ask what a tire rotation costs.").raw)
```

**Google ADK**

```bash
pip install "kaicalls[google-adk]"
```

```python
from google.adk.agents import Agent
from kaicalls.google_adk import phone_tools

root_agent = Agent(
    model="gemini-flash-latest",
    name="buyer",
    instruction="Phone businesses to get answers. Report what they said.",
    tools=phone_tools(),
)
```

Save it as `agent.py` in a folder named `buyer` and start it with `adk run buyer`.

**Haystack**

```bash
pip install "kaicalls[haystack]"
```

```python
from haystack.components.agents import Agent
from haystack.components.generators.chat import OpenAIChatGenerator
from haystack.dataclasses import ChatMessage
from kaicalls.haystack import KaiCallsToolset

agent = Agent(chat_generator=OpenAIChatGenerator(), tools=KaiCallsToolset())
result = agent.run(messages=[
    ChatMessage.from_user("Call +15125551234 and ask what a tire rotation costs.")
])
print(result["last_message"].text)
```

To load a saved pipeline that uses the toolset, tell Haystack to trust it: `Pipeline.loads(text, allowed_modules=["kaicalls.*"])`.

**Another framework**

```python
from kaicalls import PhoneTools

phone = PhoneTools()  # phone.call_business and phone.check_call are plain functions
```

These are real calls to real businesses. To approve each one first:

- **OpenAI Agents SDK:** `phone_tools(needs_approval=True)`
- **Google ADK:** `phone_tools(require_confirmation=True)`
- **LangChain:** `HumanInTheLoopMiddleware(interrupt_on={"call_business": True})` and a checkpointer
- **Haystack:** a [`ConfirmationHook`](https://docs.haystack.deepset.ai/docs/human-in-the-loop) on `call_business`

## What else you can build

**An app that knows when a call ends.** Kai posts to your server, and every request is signed.

```python
# Needs webhooks:write
hook = kai.webhooks.create(
    "https://your-app.com/kaicalls",
    events=["call.completed", "call.failed", "lead.created"],
)
# hook.webhook_secret is shown once. Save it to check signatures.
```

**A dashboard of what people said.** Read calls, transcripts, recordings and leads.

```python
transcripts = kai.transcripts.list(days=7).transcripts  # needs calls:read
leads = kai.leads.list(limit=20).leads  # needs leads:read
```

Responses work both ways: `call.summary` and `call["summary"]`.

## Everything in the box

| Resource | Methods |
|----------|---------|
| `kai.calls` | `create`, `get`, `list`, `wait` |
| `kai.recordings` | `get` |
| `kai.agents` | `list`, `get`, `create`, `update`, `versions` |
| `kai.leads` | `list`, `get`, `create`, `update`, `audit` |
| `kai.sms` | `send`, `update_prompt`, `conversations`, `messages` |
| `kai.transcripts` | `list` |
| `kai.phone_numbers` | `list`, `available`, `assign`, `release` |
| `kai.workspaces` | `list`, `get`, `create`, `update` (lifecycle actions) |
| `kai.webhooks` | `list`, `create`, `delete`, `test`, `rotate_secret` |
| `kai.analytics` | `dashboard`, `calls`, `funnel`, `agents`, `weekly`, `businesses` |
| `kai.evals` | `create`, `list`, `get`, `update`, `delete`, `run`, `get_run` |
| `kai.events` | `list`, `deliveries`, `replay`, `backfill` |
| `kai.communication_runs` | `validate`, `preview`, `create`, `list`, `pause`, `cancel`, `jobs`, `attempts` |
| `kai.agent_connections` | `connect`, `get`, `disconnect` |
| `kai.a2a` | `card`, `send` |
| `kai.discovery` | `capabilities`, `openapi`, `schemas`, `health` |
| `kai.account` | `balance`, `usage` |

Need an endpoint that isn't here? Call it directly:

```python
kai.request("GET", "/api/v1/voices")
```

## Keys and scopes

- **Keep keys on your server.** Never put a `kc_live_` key in a notebook you share, a log or a public repo.
- **Ask for the scopes you need.** The list you pass at signup is the whole list. Leave it out and the key can't place calls.
- **Texting takes more setup.** Texts need a phone number that's registered with the carriers, which costs extra. Calls work right away.
- **Phone numbers use E.164**, like `+15125551234`.

## Errors

Every error the API returns raises a `KaiCallsError` with `status`, `code` and the raw `body`.

```python
from kaicalls import KaiCallsError

try:
    kai.calls.create(agent_id=agent_id, to=to, context=context)
except KaiCallsError as err:
    if err.code == "blocked":
        print(err)  # why Kai can't place this call
```

[All error codes](https://www.kaicalls.com/docs/api/errors?utm_source=pypi&utm_medium=readme)

## Already have an agent?

Send KaiCalls texts and events to it, or let other agents talk to it over A2A: [connect your own agent](https://github.com/KaiCalls/kaicalls-python/blob/main/docs/your-own-agent.md).

## Not writing Python?

| You use | Get |
|---|---|
| Claude, ChatGPT, Cursor or another MCP client | [kaicalls-mcp](https://github.com/KaiCalls/kaicalls-mcp) |
| JavaScript or TypeScript | [`npm install kaicalls`](https://www.npmjs.com/package/kaicalls) |
| n8n | [n8n-nodes-kaicalls](https://github.com/KaiCalls/n8n-nodes-kaicalls) |
| WordPress | [KaiCalls AI Intake](https://wordpress.org/plugins/kaicalls-ai-intake/) |

Questions? Email [support@kaicalls.com](mailto:support@kaicalls.com).
