"""Capture real monitoring screenshots while the CI Docker stack is running."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("evidence")
out.mkdir(exist_ok=True)
grafana = "http://localhost:3000"
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 1440, "height": 1000})
    page = context.new_page()

    page.goto("http://localhost:8000/health", wait_until="domcontentloaded")
    page.screenshot(path=str(out / "application-health.png"))

    page.goto("http://localhost:9090/targets", wait_until="domcontentloaded")
    page.get_by_text("task-api", exact=False).first.wait_for(timeout=30000)
    page.wait_for_timeout(1500)
    page.screenshot(path=str(out / "prometheus-targets.png"), full_page=True)

    response = context.request.post(
        grafana + "/login",
        data={"user": "admin", "password": os.environ["GRAFANA_ADMIN_PASSWORD"]},
    )
    if not response.ok:
        raise RuntimeError("Grafana login failed")

    metrics = context.request.get(
        grafana + "/api/datasources/proxy/uid/prometheus/api/v1/query",
        params={"query": "sum(task_api_requests_total)"},
    )
    metrics_json = metrics.json()
    results = metrics_json["data"]["result"]
    assert metrics.ok and results and float(results[0]["value"][1]) > 0
    print("Verified request count through Grafana:", results[0]["value"][1])
    (out / "request-count.json").write_text(json.dumps(metrics_json, indent=2))

    dashboard = context.request.get(grafana + "/api/dashboards/uid/esof401-task-api")
    assert dashboard.ok
    target = grafana + dashboard.json()["meta"]["url"]
    target += "?orgId=1&from=now-1m&to=now"
    print("Opening Grafana dashboard:", target)

    try:
        page.goto(target, wait_until="domcontentloaded", timeout=60000)
        if "/login" in page.url:
            page.locator('input[name="user"]').fill("admin")
            page.locator('input[name="password"]').fill(os.environ["GRAFANA_ADMIN_PASSWORD"])
            page.get_by_role("button", name="Log in").click()
            page.goto(target, wait_until="domcontentloaded")
        page.get_by_text("Total HTTP Requests", exact=False).first.wait_for(timeout=60000)
        page.get_by_text("Average Response Time", exact=False).first.wait_for(timeout=60000)
        page.wait_for_timeout(7000)
        page.screenshot(path=str(out / "grafana-dashboard.png"), full_page=True)
    except Exception:
        print("Grafana page URL:", page.url)
        print("Grafana page text:", page.locator("body").inner_text(timeout=3000)[:1500])
        # Save a diagnostic screenshot, clearly separated from successful evidence.
        page.screenshot(path=str(out / "grafana-diagnostic.png"), full_page=True)
        raise
    finally:
        browser.close()
