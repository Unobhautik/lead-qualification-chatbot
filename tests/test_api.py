import os

os.environ["LLM_PROVIDER"] = "none"

from fastapi.testclient import TestClient  # noqa: E402

from app.api.main import app  # noqa: E402

client = TestClient(app)


def test_health():
    r = client.get("/api/health").json()
    assert r["status"] == "ok" and r["data"] == {"listings": 247, "seller_postcodes": 100, "faqs": 47}


def test_chat_round_trip_and_lead():
    t = client.post("/api/chat/start").json()
    tid = t["thread_id"]
    assert "How may I help you?" in t["reply"]
    for msg in ["hi", "Tom", "sell", "gu5 7aq", "07911 123456", "tom@example.com"]:
        r = client.post("/api/chat", json={"thread_id": tid, "message": msg}).json()
    assert r["step"] == "E3" and r["slots"]["phone"].endswith("******")
    assert any(lead["thread_id"] == tid for lead in client.get("/api/leads").json())
    hist = client.get(f"/api/chat/{tid}").json()
    assert hist["step"] == "E3" and hist["history"][0]["role"] == "bot"


def test_stream_emits_nodes_then_result():
    tid = client.post("/api/chat/start").json()["thread_id"]
    with client.stream("POST", "/api/chat/stream", json={"thread_id": tid, "message": "hi"}) as resp:
        body = "".join(resp.iter_text())
    assert "event: node" in body and "event: result" in body and "Can I get your name?" in body


def test_input_validation():
    assert client.post("/api/chat", json={"thread_id": "x", "message": "hi"}).status_code == 422
