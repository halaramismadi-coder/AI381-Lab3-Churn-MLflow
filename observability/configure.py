"""Configure the standalone Helm releases using kubectl and localhost Grafana."""
import base64
import json
import subprocess
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).parent


def kubectl(*args):
    return subprocess.check_output(["kubectl", "-n", "monitoring", *args])


def prometheus():
    cm = json.loads(kubectl("get", "cm", "prometheus-server", "-o", "json"))
    config = yaml.safe_load(cm["data"]["prometheus.yml"])
    jobs = config["scrape_configs"]
    jobs[:] = [j for j in jobs if j["job_name"] != "churn-api"]
    # The chart also discovers annotated pods. Keep one scrape per API replica.
    exclude_api = {
        "source_labels": ["__meta_kubernetes_namespace", "__meta_kubernetes_pod_label_app"],
        "regex": "churn-ml;churn-api",
        "action": "drop",
    }
    for job in jobs:
        if job["job_name"] == "kubernetes-pods":
            filters = job.setdefault("relabel_configs", [])
            if exclude_api not in filters:
                filters.insert(0, exclude_api)
    jobs.append(yaml.safe_load("""
job_name: churn-api
scrape_interval: 15s
scrape_timeout: 5s
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [churn-ml]
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app, __meta_kubernetes_pod_container_port_name, __meta_kubernetes_pod_ready]
    regex: 'churn-api;http;true'
    action: keep
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
"""))
    rules = yaml.safe_load(cm["data"]["alerting_rules.yml"]) or {}
    groups = rules.setdefault("groups", [])
    groups[:] = [g for g in groups if g["name"] != "churn-api.slo"]
    groups.extend(yaml.safe_load((ROOT / "prometheus-rules.yaml").read_text())["spec"]["groups"])
    patch = {"metadata": {"resourceVersion": cm["metadata"]["resourceVersion"]},
             "data": {"prometheus.yml": yaml.safe_dump(config),
                      "alerting_rules.yml": yaml.safe_dump(rules)}}
    print(kubectl("patch", "cm", "prometheus-server", "--type=merge", "-p", json.dumps(patch)).decode())


def grafana():
    secret = json.loads(kubectl("get", "secret", "grafana", "-o", "json"))["data"]
    auth = b":".join(base64.b64decode(secret[k]) for k in ("admin-user", "admin-password"))

    def api(path, body=None):
        req = urllib.request.Request(
            "http://127.0.0.1:3000/api/" + path,
            data=json.dumps(body).encode() if body else None,
            headers={"Authorization": "Basic " + base64.b64encode(auth).decode(),
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=90) as response:
            return json.load(response)

    url = "http://prometheus-server.monitoring.svc.cluster.local:80"
    source = next((d for d in api("datasources") if d["url"] == url and d["type"] == "prometheus"), None)
    if not source:
        source = api("datasources", {"name": "AI381 Prometheus", "type": "prometheus",
                     "access": "proxy", "url": url, "jsonData": {"timeInterval": "15s"}})["datasource"]
    dashboard = json.loads((ROOT / "grafana-dashboard.json").read_text())
    dashboard["templating"]["list"][0]["current"] = {"text": source["name"], "value": source["uid"]}
    print(api("dashboards/db", {"dashboard": dashboard, "overwrite": True}))
    print(api("datasources/uid/" + source["uid"] + "/health"))


if __name__ == "__main__":
    prometheus()
    grafana()
