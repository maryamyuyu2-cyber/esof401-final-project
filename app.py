"""A small task API with health checks, structured logs, and metrics."""
import json
import logging
import os
import time

from flask import Flask, Response, g, jsonify, request
from prometheus_client import (
    CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest
)


def create_app():
    app = Flask(__name__)
    app.logger.setLevel(logging.INFO)
    tasks = []

    registry = CollectorRegistry()
    requests = Counter(
        "task_api_requests_total", "HTTP requests",
        ["method", "endpoint", "status"], registry=registry
    )
    duration = Histogram(
        "task_api_request_duration_seconds", "HTTP response time in seconds",
        ["method", "endpoint"], registry=registry
    )

    @app.before_request
    def start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def observe(response):
        elapsed = time.perf_counter() - g.start
        endpoint = request.url_rule.rule if request.url_rule else "unknown"
        status = response.status_code
        if endpoint != "/metrics":
            requests.labels(request.method, endpoint, str(status)).inc()
            duration.labels(request.method, endpoint).observe(elapsed)
        level = logging.ERROR if status >= 500 else (
            logging.WARNING if status >= 400 else logging.INFO
        )
        app.logger.log(level, json.dumps({
            "level": logging.getLevelName(level),
            "method": request.method,
            "endpoint": endpoint,
            "status": status,
            "duration_ms": round(elapsed * 1000, 3)
        }))
        return response

    @app.get("/health")
    def health():
        return jsonify(status="healthy", service="task-api",
                       owner=os.getenv("PROJECT_OWNER", "ESOF401"))

    @app.get("/tasks")
    def list_tasks():
        return jsonify(tasks)

    @app.post("/tasks")
    def add_task():
        data = request.get_json(silent=True)
        title = data.get("title") if isinstance(data, dict) else None
        if not isinstance(title, str) or not title.strip():
            return jsonify(error="A non-empty title is required"), 400
        if len(title.strip()) > 120:
            return jsonify(error="Title must be at most 120 characters"), 400
        task = {"id": len(tasks) + 1, "title": title.strip(), "done": False}
        tasks.append(task)
        return jsonify(task), 201

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
