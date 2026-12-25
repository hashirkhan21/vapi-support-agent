import json

import httpx

import build_assistant
import review_calls
from app.tools import TOOL_SPECS


def test_assistant_config_has_every_tool_and_transfer():
    cfg = build_assistant.build("https://host.test/vapi/webhook", "+15551112222")
    tools = cfg["model"]["tools"]
    names = [t["function"]["name"] for t in tools]
    assert names == [s["name"] for s in TOOL_SPECS] + ["transferCall"]
    assert all(t["server"]["url"] == "https://host.test/vapi/webhook" for t in tools if t["type"] == "function")
    assert tools[-1]["destinations"][0]["number"] == "+15551112222"
    assert cfg["server"]["secret"] == "${VAPI_SERVER_SECRET}"
    assert "end-of-call-report" in cfg["serverMessages"]
    assert "Maple & Co." in cfg["model"]["messages"][0]["content"]


def test_push_patches_assistant_and_fills_secret(monkeypatch):
    monkeypatch.setenv("VAPI_SERVER_SECRET", "abc")
    seen = {}

    def handler(request):
        seen.update(method=request.method, url=str(request.url), auth=request.headers["authorization"], body=json.loads(request.content))
        return httpx.Response(200, json={"id": "asst_1"})

    cfg = build_assistant.build("https://h/vapi/webhook", "+1555")
    build_assistant.push(cfg, "key", "asst_1", httpx.Client(transport=httpx.MockTransport(handler)))
    assert seen["method"] == "PATCH" and seen["url"].endswith("/assistant/asst_1")
    assert seen["auth"] == "Bearer key" and seen["body"]["server"]["secret"] == "abc"


def test_push_without_secret_drops_it(monkeypatch):
    monkeypatch.delenv("VAPI_SERVER_SECRET", raising=False)
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={})

    build_assistant.push(build_assistant.build("u", "n"), "k", "a", httpx.Client(transport=httpx.MockTransport(handler)))
    assert "secret" not in seen["body"]["server"]


def test_committed_assistant_json_is_up_to_date(tmp_path):
    out = tmp_path / "a.json"
    build_assistant.main(["--out", str(out)])
    committed = (build_assistant.ROOT / "vapi" / "assistant.json").read_text()
    assert out.read_text() == committed


def test_review_flags_struggling_calls():
    recs = review_calls.load(build_assistant.ROOT / "samples" / "vapi-end-of-call-reports.json", raw=True)
    md = review_calls.review(recs)
    assert "**Calls:** 5" in md and "Transferred to a person:** 1 (20%)" in md
    assert "call-004" in md and "asked the caller to repeat 2x" in md
    assert "call-002" in md and "hung up after 12s" in md
    assert "call-001" not in md.split("Calls to listen to first")[1]
    assert review_calls.review([]) == "No calls logged yet.\n"
