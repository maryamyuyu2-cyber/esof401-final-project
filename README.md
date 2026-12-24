# ESOF401 Final Project — Task Management API

A small Python Flask project for the **From Code to Production** assignment.

## Stage 1: Application

The API stores tasks in memory (a restart clears them). It is deliberately small; use one server worker so tasks and metrics remain in the same process. It is a classroom demonstration, not an authenticated production service.

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Application health and optional project owner label |
| GET | /tasks | List tasks |
| POST | /tasks | Create a task with a JSON title |
| GET | /metrics | Prometheus-format request counts and response durations |

## Run locally in a Linux terminal (or GitHub Codespaces)

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
gunicorn --workers 1 --bind 0.0.0.0:8000 app:app
```

In another terminal:

```sh
curl http://localhost:8000/health
curl -H 'Content-Type: application/json' -d '{"title":"Learn Docker"}' http://localhost:8000/tasks
curl http://localhost:8000/tasks
curl -i -H 'Content-Type: application/json' -d '{}' http://localhost:8000/tasks
curl http://localhost:8000/metrics
```

The invalid task intentionally returns HTTP 400 and creates a warning log. The automated tests exercise health, task creation, validation, metrics, and warning/error logging.

For identifiable screenshots, set the optional PROJECT_OWNER environment variable locally to your chosen name or student ID. Do not commit personal identifiers or credentials.

## Stage 2 onward (to be completed and verified)

- Docker and Docker Compose: package and start the API.
- GitHub Actions: build, test and package on push.
- Prometheus: collect request counts and durations from /metrics.
- Grafana: visualize those metrics in two panels.

These tool configurations are not yet implemented. Follow the assignment requirements and write and explain the configurations yourself before submission.

## AI assistance

ChatGPT assisted with the starter application, test examples, and initial verification; review and understand the code and disclose the assistance in the report.
