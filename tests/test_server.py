import json

import httpx
from fastapi.testclient import TestClient

from app import calllog
from app.config import Settings
from app.server import create_app


def client(tmp_path, secret=""):
    return TestClient(create_app(Settings(vapi_secret=secret, call_log_path=tmp_path / "calls.jsonl")))


def tool_message(calls):
    return {"message": {"type": "tool-calls", "toolCallList": calls}}


def test_health(tmp_path):
    assert client(tmp_path).get("/health").json() == {"status": "ok"}


def test_tool_call_with_object_arguments(tmp_path):
    body = tool_message([{"id": "c1", "type": "function", "function": {"name": "lookup_order", "arguments": {"order_id": "MC-1042", "zip_code": "89101"}}}])
    out = client(tmp_path).post("/vapi/webhook", json=body).json()
    assert out["results"][0]["toolCallId"] == "c1"
    assert "December 29" in out["results"][0]["result"]


def test_tool_call_with_string_arguments_and_several_calls(tmp_path):
    body = tool_message([
        {"id": "a", "function": {"name": "get_policy", "arguments": json.dumps({"topic": "hours"})}},
        {"id": "b", "function": {"name": "get_policy", "arguments": "not json"}},
    ])
    results = client(tmp_path).post("/vapi/webhook", json=body).json()["results"]
    assert [r["toolCallId"] for r in results] == ["a", "b"]
    assert "9 AM" in results[0]["result"]
    assert "Missing details" in results[1]["result"]


def test_older_tool_with_tool_call_list_shape(tmp_path):
    body = {"message": {"type": "tool-calls", "toolWithToolCallList": [
        {"toolCall": {"id": "x", "function": {"name": "get_policy", "arguments": {"topic": "shipping"}}}}]}}
    out = client(tmp_path).post("/vapi/webhook", json=body).json()
    assert "3 to 6" in out["results"][0]["result"]


def test_secret_is_checked(tmp_path):
    c = client(tmp_path, secret="s3cret")
    body = {"message": {"type": "status-update"}}
    assert c.post("/vapi/webhook", json=body).status_code == 401
    assert c.post("/vapi/webhook", json=body, headers={"x-vapi-secret": "wrong"}).status_code == 401
    assert c.post("/vapi/webhook", json=body, headers={"x-vapi-secret": "s3cret"}).status_code == 200
    assert c.post("/vapi/webhook", json=body, headers={"Authorization": "Bearer s3cret"}).status_code == 200


def test_bad_json_is_400(tmp_path):
    r = client(tmp_path).post("/vapi/webhook", content=b"{oops", headers={"content-type": "application/json"})
    assert r.status_code == 400


def test_other_messages_are_acknowledged(tmp_path):
    assert client(tmp_path).post("/vapi/webhook", json={"message": {"type": "transcript"}}).json() == {}


def test_end_of_call_report_is_logged(tmp_path):
    report = {"type": "end-of-call-report", "endedReason": "assistant-forwarded-call", "durationSeconds": 80,
              "call": {"id": "call-9"}, "analysis": {"summary": "Billing question."},
              "artifact": {"messages": [{"role": "bot", "message": "Hi"}, {"role": "user", "message": "charged twice"},
                                        {"role": "tool_calls", "toolCalls": [{"function": {"name": "transferCall"}}]}]}}
    client(tmp_path).post("/vapi/webhook", json={"message": report})
    rec = json.loads((tmp_path / "calls.jsonl").read_text().splitlines()[0])
    assert rec["call_id"] == "call-9" and rec["transferred"] is True
    assert rec["tools_used"] == ["transferCall"]
    assert [m["role"] for m in rec["messages"]][:2] == ["assistant", "user"]


def test_forward_to_make_sends_slim_record_and_never_raises():
    seen = {}

    def ok(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200)

    rec = {"call_id": "c", "tools_used": ["a", "b"], "messages": [{"role": "user", "text": "private"}]}
    assert calllog.forward_to_make(rec, "https://hook.make.test/x", httpx.Client(transport=httpx.MockTransport(ok)))
    assert "messages" not in seen["body"] and seen["body"]["tools_used"] == "a, b"

    failing = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    assert calllog.forward_to_make(rec, "https://hook.make.test/x", failing) is False
    assert calllog.forward_to_make(rec, "") is False
