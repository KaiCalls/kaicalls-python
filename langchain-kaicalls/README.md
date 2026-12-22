<p align="center">
  <a href="https://www.kaicalls.com/docs/api?utm_source=pypi&utm_medium=langchain">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/KaiCalls/kaicalls-python/main/assets/langchain-hero-dark.webp">
      <img src="https://raw.githubusercontent.com/KaiCalls/kaicalls-python/main/assets/langchain-hero-light.webp" alt="KaiCalls. Give LangChain a phone. Kai calls the business, asks the question, and your agent gets the answer back. pip install langchain-kaicalls" width="100%">
    </picture>
  </a>
</p>

Some answers are only available by phone: what's in stock, what a job costs, whether there's a table at seven. This package gives a LangChain or LangGraph agent two tools for that. Kai makes a real call, talks to whoever picks up, and your agent reads what they said.

| Tool | What it does |
|---|---|
| `call_business` | Phones a business in the US or Canada, asks your question and returns the answer |
| `check_call` | Gets the result of a call that was still going. It never places a call |

## Set up

```bash
pip install langchain-kaicalls "langchain[openai]"
```

You need a KaiCalls API key with `calls:write` and `calls:read`, and the id of the assistant that places your calls.

- **New to KaiCalls?** [Sign up from Python](https://github.com/KaiCalls/kaicalls-python#make-your-first-call) and you get both.
- **Have an account?** [Make a key](https://www.kaicalls.com/dashboard/settings/api-keys?utm_source=pypi&utm_medium=langchain), then find your assistant's id with the SDK's [`agents.list()`](https://github.com/KaiCalls/kaicalls-python#everything-in-the-box). Listing needs `agents:read` too.

```bash
export KAICALLS_API_KEY="kc_live_..."
export KAICALLS_AGENT_ID="..."
export OPENAI_API_KEY="sk-..."  # for the example model below
```

## Use it in an agent

```python
from langchain.agents import create_agent
from langchain_kaicalls import KaiCallsToolkit

agent = create_agent("openai:gpt-6-luna", tools=KaiCallsToolkit().get_tools())
result = agent.invoke({"messages": [
    {"role": "user", "content": "Call +15125551234 and ask if they have a 50-gallon gas water heater in stock."}
]})
print(result["messages"][-1].content)
```

Any chat model that supports tool calling works. You can also pass `agent_id`, `api_key` and `wait_timeout` to `KaiCallsToolkit`.

## Use a tool on its own

```python
from langchain_kaicalls import KaiCallsToolkit

call_business, check_call = KaiCallsToolkit().get_tools()
print(call_business.invoke({
    "phone_number": "+15125551234",
    "question": "What does a tire rotation cost, and is an appointment needed?",
}))
```

## Approve each call first

These are real calls to real businesses. LangChain can pause before each one and wait for your yes.

```python
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_kaicalls import KaiCallsToolkit
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

agent = create_agent(
    "openai:gpt-6-luna",
    tools=KaiCallsToolkit().get_tools(),
    middleware=[HumanInTheLoopMiddleware(interrupt_on={"call_business": True})],
    checkpointer=InMemorySaver(),
)
config = {"configurable": {"thread_id": "1"}}
result = agent.invoke({"messages": [
    {"role": "user", "content": "Call +15125551234 and ask what time they close today."}
]}, config)

print(result["__interrupt__"][0].value["action_requests"])
answer = "approve" if input("Place this call? (y/n) ") == "y" else "reject"
result = agent.invoke(Command(resume={"decisions": [{"type": answer}]}), config)
print(result["messages"][-1].content)
```

## Good to know

- Calls cost 22 cents a minute, billed by the second. A new account starts with $5 of call credit and no card.
- `call_business` waits up to 10 minutes for the call to finish. After that it returns a call id, and the agent uses `check_call`.
- Kai calls businesses from 8am to 9pm their time. Outside those hours the call is saved for the next window, and the tool says when. A saved call has no id yet, so find its result in your KaiCalls dashboard.
- If the connection drops while a call is being placed, the retry can't dial twice.

Built on the [`kaicalls`](https://pypi.org/project/kaicalls/) Python SDK, which also has tools for the OpenAI Agents SDK and CrewAI. Questions? Email [support@kaicalls.com](mailto:support@kaicalls.com). MIT licensed.
