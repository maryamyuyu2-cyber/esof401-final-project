import logging

import pytest

import app as module


@pytest.fixture
def client():
    return module.create_app().test_client()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json["status"] == "healthy"


def test_create_and_list_task(client):
    assert client.get("/tasks").json == []
    response = client.post("/tasks", json={"title": "Study Docker"})
    assert response.status_code == 201
    assert response.json == {"id": 1, "title": "Study Docker", "done": False}
    assert client.get("/tasks").json == [response.json]


@pytest.mark.parametrize("body", [{}, {"title": ""}, {"title": 42}, {"title": "x" * 121}, []])
def test_invalid_task(client, body):
    response = client.post("/tasks", json=body)
    assert response.status_code == 400
    assert "error" in response.json


def test_metrics(client):
    client.get("/health")
    client.post("/tasks", json={})
    response = client.get("/metrics")
    assert response.status_code == 200
    assert 'task_api_requests_total{endpoint="/health",method="GET",status="200"} 1.0' in response.text
    assert 'task_api_requests_total{endpoint="/tasks",method="POST",status="400"} 1.0' in response.text
    assert "task_api_request_duration_seconds_bucket" in response.text


def test_warning_log(client, caplog):
    with caplog.at_level(logging.WARNING):
        client.post("/tasks", json={})
    assert any('"status": 400' in record.message for record in caplog.records)


def test_error_log(client, caplog, monkeypatch):
    def fail(*args):
        raise RuntimeError("Simulated failure in test")
    monkeypatch.setattr(module, "generate_latest", fail)
    with caplog.at_level(logging.ERROR):
        response = client.get("/metrics")
    assert response.status_code == 500
    assert any('"status": 500' in record.message for record in caplog.records)
