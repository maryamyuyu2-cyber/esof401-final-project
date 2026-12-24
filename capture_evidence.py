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
    assert "Maryam Alkhzraji" in dashboard.json()["dashboard"]["title"]
    print("Verified named Grafana dashboard:", dashboard.json()["dashboard"]["title"])
    save_json("dashboard-definition.json", dashboard.json()["dashboard"])

    # Browser screenshots are optional; JSON evidence above is required.
    # Retry with a second browser engine if a frontend cannot load.
    def capture(page, url, name, expected):
        failures = []
        page.on("requestfailed", lambda r: failures.append(
            r.url.split("?")[0] + " " + str(r.failure)))
        page.on("response", lambda r: failures.append(
            r.url.split("?")[0] + " HTTP " + str(r.status)) if r.status >= 400 else None)
        page.on("pageerror", lambda e: failures.append(str(e)))
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_function(
                "(words) => words.every(w => document.body.innerText.toLowerCase().includes(w.toLowerCase()))",
                arg=expected, timeout=30000)
            page.wait_for_timeout(5000)
            body = page.locator("body").inner_text()
            if "failed to load its application files" in body.lower():
                raise RuntimeError("Grafana frontend did not load")
            page.screenshot(path=str(out / (name + ".png")), full_page=True)
            print("Screenshot captured:", name)
            return True
        except Exception as exc:
            print("::warning::Optional screenshot failed for " + name + ": " + str(exc))
            try:
                print("Page URL:", page.url)
                print("Page text:", page.locator("body").inner_text(timeout=3000)[:1000])
                page.screenshot(path=str(out / (name + "-diagnostic.png")), full_page=True)
            except Exception:
                pass
            return False
        finally:
            if failures:
                print("Browser diagnostics:", json.dumps(failures[:20]))

    capture(page, app + "/health", "application-health", ["healthy"])
    captures = [
        (prometheus + "/targets", "prometheus-targets", ["task-api"]),
        (grafana + dashboard.json()["meta"]["url"] + "?orgId=1&from=now-5m&to=now",
         "grafana-dashboard", ["Maryam Alkhzraji", "Total HTTP Requests", "Average Response Time"]),
    ]
    missing = [item for item in captures if not capture(context.new_page(), *item)]
    browser.close()

    if missing:
        try:
            browser = p.firefox.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 1000})
            login = context.request.post(grafana + "/login", data={
                "user": "admin", "password": os.environ["GRAFANA_ADMIN_PASSWORD"]
            })
            assert login.ok
            for item in missing:
                if capture(context.new_page(), *item):
                    (out / (item[1] + "-diagnostic.png")).unlink(missing_ok=True)
            browser.close()
        except Exception as exc:
            print("::warning::Firefox fallback unavailable: " + str(exc))
