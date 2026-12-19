# Churn feature drift

The live Envoy route returned 300 probabilities for the seeded synthetic sample in [shifted_requests.csv](shifted_requests.csv). Mean predicted churn was 90.9%. Evidently compared only the five input columns with 1,200 rows from data/churn_v1.csv.

| Feature | Distance | Score |
|---|---|---:|
| Monthly charges | Normalized Wasserstein | 1.841 |
| Tenure | Jensen–Shannon | 0.697 |
| Support calls | Jensen–Shannon | 0.717 |
| Contract | Jensen–Shannon | 0.274 |
| Internet service | Jensen–Shannon | 0.294 |

All five exceed 0.1, surpassing the 50% share needed for dataset drift. The generator deliberately favors short tenures, high bills, frequent support calls, monthly contracts and fiber. See the [interactive report](drift_report.html) and [raw metrics](drift_summary.json).

This demonstrates sensitivity to a known shift. The sample has no churn labels. For real traffic, check collection changes and customer mix first, then compare calibration and performance on labeled outcomes before deciding whether to retrain.
