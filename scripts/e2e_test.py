"""End-to-end test against a RUNNING deployment (Docker Compose or Kubernetes).

It goes through the frontend's Nginx, exactly like a browser:
  dashboard data -> pick a customer -> prediction with SHAP + recommendations ->
  bulk CSV prediction -> drift -> analytics -> Prometheus metrics.

Usage (from the project root, with the app running):
    python scripts/e2e_test.py --base-url http://localhost:8088          # Docker Compose
    python scripts/e2e_test.py --base-url http://localhost:8089          # kubectl port-forward
Exit code 0 = all checks passed.
"""

import argparse
import io
import json
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ml.data_generation.generate_dataset import generate  # noqa: E402
from ml.features import INPUT_FEATURES  # noqa: E402

RESULTS = []


def call(base, path, body=None, files=None):
    headers, data = {}, None
    if body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    if files:
        boundary = uuid.uuid4().hex
        name, content = files
        data = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
                f"Content-Type: text/csv\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    request = urllib.request.Request(base + path, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read()
            return response.status, json.loads(raw) if "json" in response.headers.get("content-type", "") else raw.decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def check(name, condition, detail=""):
    RESULTS.append((name, bool(condition)))
    print(f"[{'PASS' if condition else 'FAIL'}] {name} {detail}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8088")
    base = parser.parse_args().base_url.rstrip("/")

    status, page = call(base, "/")
    check("frontend page loads", status == 200 and "<div id=\"root\">" in page)

    status, ready = call(base, "/api/health/ready")
    check("backend ready through Nginx", status == 200 and ready.get("status") == "ready", ready.get("model_version", ""))

    status, overview = call(base, "/api/analytics/overview")
    check("dashboard data", status == 200 and overview["total_customers"] > 0,
          f"{overview.get('total_customers')} customers, {overview.get('high_risk_customers')} high risk")

    status, customers = call(base, "/api/customers?risk=High&limit=1")
    customer_id = customers["customers"][0]["customer_id"]
    status, explained = call(base, f"/api/explain/{customer_id}")
    check("select a customer -> prediction + SHAP + recommendations",
          status == 200 and explained["explanation"]["top_factors"] and explained["recommendations"],
          f"{customer_id}: {explained.get('churn_probability')} {explained.get('risk_level')}")

    status, result = call(base, "/api/predict", body=explained["customer"])
    check("enter a customer -> same prediction", status == 200 and result["churn_probability"] == explained["churn_probability"])

    frame = generate(rows=400, seed=99, scenario="tariff_hike")
    buffer = io.StringIO()
    frame[["customer_id"] + INPUT_FEATURES].to_csv(buffer, index=False)
    status, bulk = call(base, "/api/predict/bulk", files=("customers.csv", buffer.getvalue().encode()))
    check("bulk CSV prediction", status == 200 and bulk["summary"]["rows"] > 390, json.dumps(bulk.get("summary", {}))[:120])

    status, drift = call(base, "/api/drift")
    check("drift detected after tariff-hike upload", status == 200 and drift.get("overall_status") in ("moderate", "significant"),
          f"{drift.get('overall_status')} max PSI {drift.get('max_psi')}")

    for path in ("/api/analytics/operators", "/api/analytics/circles", "/api/analytics/segments",
                 "/api/analytics/revenue-risk", "/api/model-metrics", "/api/model-history"):
        status, _ = call(base, path)
        check(f"GET {path}", status == 200)

    failed = [name for name, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
