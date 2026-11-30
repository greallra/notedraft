import pytest
from fastapi.testclient import TestClient

from notedraft import app as app_module
from notedraft.draft import DraftError

KEY = "test-key"
BODY = {"text": "45 min w/ Jamie. mands 8/10.", "client_name": "Jamie", "minutes": 45}
FAKE_RESULT = {"billing": {"code": "97153", "units": 3, "reason": "x"}, "warnings": [], "model": "claude-opus-5-5"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("NOTEDRAFT_API_KEY", KEY)
    monkeypatch.setattr(app_module, "draft_note", lambda text, name, minutes: FAKE_RESULT)
    return TestClient(app_module.app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("headers", [{}, {"x-api-key": "wrong"}])
def test_rejects_missing_or_wrong_key(client, headers):
    assert client.post("/draft-note", json=BODY, headers=headers).status_code == 401


def test_rejects_everything_when_server_has_no_key(client, monkeypatch):
    monkeypatch.delenv("NOTEDRAFT_API_KEY")
    assert client.post("/draft-note", json=BODY, headers={"x-api-key": ""}).status_code == 401


def test_accepts_correct_key(client):
    response = client.post("/draft-note", json=BODY, headers={"x-api-key": KEY})
    assert response.status_code == 200
    assert response.json() == FAKE_RESULT


@pytest.mark.parametrize(
    "body",
    [
        {**BODY, "text": ""},
        {**BODY, "text": "x" * 2001},
        {**BODY, "minutes": 0},
        {"client_name": "Jamie"},
    ],
)
def test_rejects_bad_requests(client, body):
    assert client.post("/draft-note", json=body, headers={"x-api-key": KEY}).status_code == 422


def test_draft_error_becomes_422(client, monkeypatch):
    def fail(*_):
        raise DraftError("Billing code '90837' is not allowed.")

    monkeypatch.setattr(app_module, "draft_note", fail)
    response = client.post("/draft-note", json=BODY, headers={"x-api-key": KEY})
    assert response.status_code == 422
    assert "90837" in response.json()["detail"]
