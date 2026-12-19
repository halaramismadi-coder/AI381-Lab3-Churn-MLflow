# Churn API Service Level Objective (SLO)

## Overview

| Item | Definition |
|---|---|
| **Service** | `churn-api` (`POST /predict`) |
| **SLI (Indicator)** | Proportion of `POST /predict` requests completing in `<= 200 ms` (`0.2s`), measured from `http_request_duration_seconds_bucket{path="/predict"}` |
| **SLO (Objective)** | **95% of `/predict` requests complete within 200 ms** over a rolling 30-day window (equivalently, p95 latency `<= 0.2s`) |
| **Error Budget** | **5%** of `/predict` requests may exceed 200 ms |
| **Alert Rule** | `ChurnApiSLOLatencyBreach` in [prometheus-rules.yaml](prometheus-rules.yaml) |

## PromQL Expressions

**Good-latency SLI ratio (5m window):**
```promql
histogram_fraction(0, 0.2, sum by (le) (rate(http_request_duration_seconds_bucket{path="/predict"}[5m])))
```

**p95 latency used for fast alert detection (2m window):**
```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(http_request_duration_seconds_bucket{path="/predict"}[2m]))
) > 0.2
```

## Alert Policy

- **Alert Name:** `ChurnApiSLOLatencyBreach`
- **Condition:** `/predict` p95 latency exceeds `0.2s` (`200 ms`) continuously for `1m`.
- **Severity:** `warning`
- **Action:** Check HPA replica scaling (`kubectl get hpa -n churn-ml`), pod CPU throttling (`kubectl top pods -n churn-ml`), and model inference batch/feature preprocessing overhead.

## Design Rationale & Trade-offs

- **Why 200 ms at p95?** Single-row tabular inference with `scikit-learn` + `pandas` normally runs in 5–30 ms. Setting the SLO at 200 ms leaves headroom for container CPU throttling and pod cold starts while catching saturation before users time out.
- **Trade-off:** A tighter threshold (e.g., 25 ms) causes noisy false-positive alerts during normal Python GC pauses or HPA scale-up transitions; a looser threshold (e.g., 2 s) hides saturation until the service is severely overloaded.

## Measurement limits

The original image had adjacent bounds of 100 and 250 ms. Prometheus 3.17 interpolates within that range for both the fraction and p95. The updated image adds a 200 ms boundary. Wait until the measurement window contains only the new bucket layout before treating the fraction as exact. No traffic yields an undefined fraction.

For the objective, use the following query with 30 days of retained data. A short load test demonstrates the alert policy and cannot establish monthly compliance.

```promql
histogram_fraction(0, 0.2, sum by (le) (increase(http_request_duration_seconds_bucket{path="/predict"}[30d])))
```
