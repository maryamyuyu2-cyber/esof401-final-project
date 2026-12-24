# ESOF401 — Task Management API

Small Flask API for the From Code to Production assignment. The project packages, tests, deploys and monitors a demonstration application using three delivery phases: Docker, GitHub Actions, and Prometheus/Grafana.

## Application
Tasks are stored in memory; restarting the application clears them. A single Gunicorn worker keeps tasks and metrics within the same process. This is an unauthenticated classroom demo, not a production-hosted service.

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Health status |
| GET | /tasks | List tasks |
| POST | /tasks | Create a task with a JSON title |
| GET | /metrics | Prometheus-format request and duration metrics |

## Run with Docker Compose
Install Docker Engine and the Compose plugin (or Docker Desktop), then clone the repository or download and extract it. Open a terminal in the project root.

On Linux/macOS:
```sh
export GRAFANA_ADMIN_PASSWORD="$(openssl rand -hex 16)"
docker compose up -d --build
docker compose ps
```

On Windows PowerShell:
```powershell
$env:GRAFANA_ADMIN_PASSWORD = [guid]::NewGuid().ToString("N")
docker compose up -d --build
docker compose ps
```

The password exists only in the current shell. Do not commit credentials.

Open:
- Application health: http://localhost:8000/health
- Prometheus targets: http://localhost:9090/targets
- Grafana: http://localhost:3000 (user: admin; password: the generated environment variable)
- Grafana dashboard: http://localhost:3000/d/esof401-task-api/esof401-task-api-monitoring-maryam-alkhzraji

Send traffic on Linux/macOS:
```sh
curl http://localhost:8000/health
curl -H 'Content-Type: application/json' -d '{"title":"Learn Docker"}' http://localhost:8000/tasks
curl http://localhost:8000/tasks
curl -i -H 'Content-Type: application/json' -d '{}' http://localhost:8000/tasks
```

On Windows PowerShell:
```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/tasks -Method Post -ContentType application/json -Body '{"title":"Learn Docker"}'
Invoke-RestMethod http://localhost:8000/tasks
curl.exe -i -X POST -H "Content-Type: application/json" -d "{}" http://localhost:8000/tasks
```

Wait at least 10 seconds for Prometheus scrapes, then open the dashboard. Run `docker compose logs app` to inspect structured request logs. Stop the stack with `docker compose down`.

## Local tests without Docker
```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -v
```
Windows activation: `.venv\Scripts\Activate.ps1`.

## CI/CD and monitoring
The workflow runs on push to main or manual dispatch. It installs Python dependencies, compiles the app, runs automated tests, generates an ephemeral Grafana password, builds the Docker image, starts all three services, sends valid and invalid requests, validates the monitoring endpoints, and tears down the stack. The capture helper verifies live request count and average response time through the Grafana data source and uploads JSON evidence and available screenshots as an Actions artifact. Diagnostic screenshots are explicitly marked, not successful dashboard images.

Prometheus scrapes `app:8000/metrics` every five seconds. Grafana provisions the Prometheus data source and a dashboard titled ESOF401 - Task API Monitoring - Maryam Alkhzraji with two panels: total HTTP requests and cumulative average response latency (milliseconds).

Verified run: https://github.com/maryamyuyu2-cyber/esof401-final-project/actions/runs/51664616250
- 10 automated tests passed in the initial CI demonstration.
- Prometheus target UP and Grafana dashboard configuration verified.
- In the evidence run, the Grafana data source returned 42 requests and average response duration of approximately 0.107 ms.
- The automated browser could not fully render the Grafana/Prometheus front ends in that run; use the local browser instructions for visual dashboard evidence. API measurements are verified independently.

## Configuration files
- `Dockerfile` and `docker-compose.yml`
- `.github/workflows/ci.yml`
- `prometheus.yml`
- `grafana/provisioning/datasources/datasource.yml`
- `grafana/provisioning/dashboards/provider.yml`
- `grafana/dashboards/task-api.json`
- `capture_evidence.py` (optional screenshot capture and required live metric checks)

## AI assistance
ChatGPT assisted with starter code, tests, configuration explanations, README drafting, debugging, and evidence automation. The student entered the deployment and monitoring configurations with guidance and reviewed the actual CI results. Configuration and screenshots should be understood and explained in the student's own words in the final report.
