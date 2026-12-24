"""Validate live monitoring data and attempt optional browser screenshots."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("evidence")
out.mkdir(exist_ok=True)
grafana = "http://127.0.0.1:3000"
prometheus = "http://127.0.0.1:9090"
app = "http://127.0.0.1:8000"

def save_json(name, value):
    (out / name).write_text(json.dumps(value, indent=2), encoding="utf-8")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 1440, "height": 1000})
    page = context.new_page()

    # Verify the live backends first. These checks are required, not optional.
    health = context.request.get(app + "/health")
    assert health.ok and health.json()["status"] == "healthy"
    save_json("application-health.json", health.json())
    targets = context.request.get(prometheus + "/api/v1/targets")
    assert targets.ok
    active = targets.json()["data"]["activeTargets"]
    assert any(t["health"] == "up" and t["labels"]["job"] == "task-api" for t in active)
    save_json("prometheus-targets.json", targets.json())

    login = context.request.post(grafana + "/login", data={
        "user": "admin", "password": os.environ["GRAFANA_ADMIN_PASSWORD"]
    })
    assert login.ok, "Grafana login failed"

    proxy = grafana + "/api/datasources/proxy/uid/prometheus/api/v1/query"
    for name, expr in [
        ("request-count", "sum(task_api_requests_total)"),
        ("average-response-ms", "1000 * sum(task_api_request_duration_seconds_sum) / clamp_min(sum(task_api_request_duration_seconds_count), 1)"),
    ]:
        response = context.request.get(proxy, params={"query": expr})
        assert response.ok
        data = response.json()
        results = data["data"]["result"]
        assert results, "No metric samples"
        value = float(results[0]["value"][1])
        assert value > 0 if name == "request-count" else value >= 0
        print("Verified live metric", name, "=", value)
        save_json(name + ".json", data)

    dashboard = context.request.get(grafana + "/api/dashboards/uid/esof401-task-api")
    assert dashboard.ok and len(dashboard.json()["dashboard"]["panels"]) >= 2
    save_json("dashboard-definition.json", dashboard.json()["dashboard"])

    # Optional images: a screenshot failure must not hide the verified readings.
    def capture(url, name, expected):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(10000)
            body = page.locator("body").inner_text(timeout=10000)
            if not all(item.lower() in body.lower() for item in expected):
                print("::warning::UI text did not match for " + name)
                print("Page URL:", page.url)
                print("Page text:", body[:1200])
                page.screenshot(path=str(out / (name + "-diagnostic.png")), full_page=True)
            else:
                page.screenshot(path=str(out / (name + ".png")), full_page=True)
                print("Screenshot captured:", name)
        except Exception as exc:
            print("::warning::Optional screenshot failed for " + name + ": " + str(exc))
            try:
                page.screenshot(path=str(out / (name + "-diagnostic.png")), full_page=True)
            except Exception:
                pass

    capture(app + "/health", "application-health", ["healthy"])
    capture(prometheus + "/targets", "prometheus-targets", ["task-api"])
    url = grafana + dashboard.json()["meta"]["url"] + "?orgId=1&from=now-5m&to=now"
    capture(url, "grafana-dashboard", ["Total HTTP Requests", "Average Response Time"])
    browser.close()
