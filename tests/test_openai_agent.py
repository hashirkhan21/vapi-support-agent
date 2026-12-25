import json

import httpx

from evals.agents import OpenAIChatAgent
from evals.scoring import score


def fake_model(replies):
    """A stand-in for the chat completions endpoint that returns canned replies in order."""
    requests = []
    it = iter(replies)

    def handler(request):
        requests.append(json.loads(request.content))
        assert request.headers["authorization"] == "Bearer test-key"
        assert request.url.path.endswith("/chat/completions")
        return httpx.Response(200, json={"choices": [{"message": next(it)}]})

    return httpx.Client(transport=httpx.MockTransport(handler)), requests


def call(cid, name, args):
    return {"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


def test_tool_calls_run_real_tools_and_feed_results_back():
    client, requests = fake_model([
        {"role": "assistant", "content": None, "tool_calls": [call("t1", "lookup_order", {"order_id": "MC-1042", "zip_code": "89101"})]},
        {"role": "assistant", "content": "It shipped with UPS and arrives December 29."},
    ])
    agent = OpenAIChatAgent(api_key="test-key", client=client, base_url="https://fake.test/v1")
    transcript = agent.run({"id": "s", "caller": ["Where's MC 1042? ZIP 89101."]})
    tool = next(e for e in transcript if e["role"] == "tool")
    assert "December 29" in tool["result"]
    second = requests[1]["messages"]
    assert second[-1] == {"role": "tool", "tool_call_id": "t1", "content": tool["result"]}
    assert {t["function"]["name"] for t in requests[0]["tools"]} >= {"lookup_order", "transferCall"}
    assert requests[0]["messages"][0]["role"] == "system"


def test_transfer_ends_the_scripted_call():
    client, requests = fake_model([
        {"role": "assistant", "content": "Connecting you now.", "tool_calls": [call("t1", "transferCall", {"destination": "support_team", "summary": "x"})]},
    ])
    agent = OpenAIChatAgent(api_key="test-key", client=client)
    sc = {"id": "s", "caller": ["Get me a person.", "Hello?"], "expect": {"handoff": True}}
    transcript = agent.run(sc)
    assert len(requests) == 1  # second caller line never sent
    assert score(sc, transcript).passed
