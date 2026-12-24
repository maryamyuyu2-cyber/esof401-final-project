"""Capture real monitoring screenshots while the CI Docker stack is running."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("evidence")
out.mkdir(exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 1440, "height": 1000})
    page = context.new_page()

    # The request context shares login cookies with the browser.
    response = context.request.post(
        "http://127.0.0.1:3000/login",
        data={"user": "admin", "password": os.environ["GRAFANA_ADMIN_PASSWORD"]},
    )
    if not response.ok:
        raise RuntimeError("Grafana login failed")
    
    # Verify the real request metric through Grafana before taking screenshots.
    metrics = context.request.get(
        "http://127.0.0.1:3000/api/datasources/proxy/uid/prometheus/api/v1/query",
        params={"query": "sum(task_api_requests_total)"},
    )
    metrics_json = metrics.json()
    results = metrics_json["data"]["result"]
    assert metrics.ok and results and float(results[0]["value"][1]) > 0
    print("Verified request count through Grafana:", results[0]["value"][1])
    (out / "request-count.json").write_text(json.dumps(metrics_json, indent=2))

    page.goto(
        "http://127.0.0.1:3000/d/esof401-task-api/task-api-monitoring"
        "?orgId=1&from=now-5m&to=now",
        wait_until="domcontentloaded",
    )
    page.get_by_text("Total HTTP Requests", exact=True).wait_for(timeout=30000)
    page.get_by_text("Average Response Time", exact=True).wait_for(timeout=30000)
    page.wait_for_timeout(7000)
    page.screenshot(path=str(out / "grafana-dashboard.png"), full_page=True)

    page.goto("http://127.0.0.1:9090/targets", wait_until="domcontentloaded")
    page.get_by_text("task-api", exact=False).first.wait_for(timeout=30000)
    page.wait_for_timeout(1500)
    page.screenshot(path=str(out / "prometheus-targets.png"), full_page=True)
    
    page.goto("http://127.0.0.1:8000/health", wait_until="domcontentloaded")
    page.screenshot(path=str(out / "application-health.png"))
    browser.close()
