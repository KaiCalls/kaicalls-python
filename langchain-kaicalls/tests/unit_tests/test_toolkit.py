"""LangChain's standard tool tests, run against both tools. No call is placed."""

from __future__ import annotations

import pytest
from langchain_kaicalls import KaiCallsToolkit
from langchain_tests.unit_tests import ToolsUnitTests


def tools():
    return {
        tool.name: tool
        for tool in KaiCallsToolkit(agent_id="agent_test", api_key="kc_test_key").get_tools()
    }


class TestCallBusiness(ToolsUnitTests):
    @property
    def tool_constructor(self):
        return tools()["call_business"]

    @property
    def tool_invoke_params_example(self):
        return {"phone_number": "+15125551234", "question": "Are you open on Sunday?"}


class TestCheckCall(ToolsUnitTests):
    @property
    def tool_constructor(self):
        return tools()["check_call"]

    @property
    def tool_invoke_params_example(self):
        return {"call_id": "call_test"}


def test_reads_settings_from_the_environment(monkeypatch):
    monkeypatch.setenv("KAICALLS_AGENT_ID", "agent_env")
    monkeypatch.setenv("KAICALLS_API_KEY", "kc_env_key")
    assert [t.name for t in KaiCallsToolkit().get_tools()] == ["call_business", "check_call"]


def test_missing_agent_id_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("KAICALLS_AGENT_ID", raising=False)
    with pytest.raises(ValueError, match="KAICALLS_AGENT_ID"):
        KaiCallsToolkit(api_key="kc_test_key").get_tools()


def test_the_key_is_never_printed():
    assert "kc_test_key" not in repr(KaiCallsToolkit(agent_id="a", api_key="kc_test_key"))


def test_a_bad_number_places_no_call():
    out = tools()["call_business"].invoke({"phone_number": "555-1234", "question": "Open?"})
    assert out.startswith("No call was placed")
