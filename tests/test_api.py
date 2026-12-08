import pytest
from fastapi.testclient import TestClient

from app import api
from app.agent import Agent
from tests.conftest import ScriptedLLM, final, tool


@pytest.fixture
def client(settings, monkeypatch):
    llm = ScriptedLLM([
        tool("run_sql", sql="SELECT region, COUNT(*) AS customers FROM customers GROUP BY region"),
        tool("make_chart", chart_type="bar", x="region", y="customers", title="Customers by region"),
        final("The North has the most customers."),
    ])
    agent = Agent(settings, llm)
    api.app.dependency_overrides[api.get_agent] = lambda: agent
    api._hits.clear()
    monkeypatch.delenv("API_KEY", raising=False)
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_ask_returns_answer_sql_rows_chart(client):
    r = client.post("/ask", json={"question": "How many customers per region?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["answer"].startswith("The North")
    assert body["columns"] == ["region", "customers"] and len(body["rows"]) == 5
    assert body["chart"]["data"][0]["type"] == "bar"
    assert [s["tool"] for s in body["steps"]] == ["run_sql", "make_chart"]


def test_ask_is_logged_and_stats(client):
    client.post("/ask", json={"question": "How many customers per region?"})
    s = client.get("/stats").json()
    assert s["questions"] == 1 and s["success_rate_pct"] == 100.0


def test_validation(client):
    assert client.post("/ask", json={"question": "hi"}).status_code == 422  # too short


def test_api_key(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "secret")
    assert client.post("/ask", json={"question": "How many customers?"}).status_code == 401
    assert client.get("/stats", headers={"X-API-Key": "secret"}).status_code == 200


def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(api, "RATE_LIMIT", 0)
    assert client.post("/ask", json={"question": "How many customers?"}).status_code == 429
