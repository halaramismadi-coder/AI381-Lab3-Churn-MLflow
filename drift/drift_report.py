"""Generate deliberately shifted requests and produce an Evidently data drift report.

Usage:
    python drift/drift_report.py
    python drift/drift_report.py --api-url http://localhost:8080 --n-samples 200
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src import schema

DEFAULT_REFERENCE = Path("data/churn_v1.csv")
DEFAULT_OUT_DIR = Path("drift")


def generate_shifted_requests(n_samples: int = 300, seed: int = 42) -> pd.DataFrame:
    """Create deliberately shifted customer requests compared to data/churn_v1.csv."""
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "tenure_months": rng.integers(1, 10, size=n_samples),
            "monthly_charges": np.round(rng.uniform(95.0, 145.0, size=n_samples), 2),
            "contract": rng.choice(
                ["month-to-month", "one-year", "two-year"],
                size=n_samples,
                p=[0.88, 0.09, 0.03],
            ),
            "internet_service": rng.choice(
                ["fiber", "dsl", "none"],
                size=n_samples,
                p=[0.85, 0.12, 0.03],
            ),
            "support_calls": rng.integers(3, 11, size=n_samples),
        }
    )


def score_via_api(df: pd.DataFrame, api_url: str) -> pd.DataFrame:
    """Send shifted requests to the live /predict endpoint and attach predicted probabilities."""
    import httpx

    base = api_url.rstrip("/")
    probs = []
    with httpx.Client(timeout=10.0) as client:
        for record in df[schema.FEATURES].to_dict(orient="records"):
            resp = client.post(f"{base}/predict", json=record)
            resp.raise_for_status()
            probs.append(resp.json()["churn_probability"])
    scored = df.copy()
    scored["predicted_churn_probability"] = probs
    return scored


def run_evidently(reference_df: pd.DataFrame, current_df: pd.DataFrame, out_dir: Path) -> Path:
    """Run Evidently DataDriftPreset (supports both 0.7+ and 0.6.x APIs) and write HTML + JSON."""
    html_path = out_dir / "drift_report.html"
    json_path = out_dir / "drift_summary.json"

    try:
        from evidently import Report
        from evidently.presets import DataDriftPreset

        report = Report([DataDriftPreset()])
        eval_result = report.run(current_df, reference_df)
        eval_result.save_html(str(html_path))
        json_path.write_text(eval_result.json())
    except ImportError:
        from evidently.metric_preset import DataDriftPreset
        from evidently.report import Report

        report = Report(metrics=[DataDriftPreset()])
        report.run(reference_data=reference_df, current_data=current_df)
        report.save_html(str(html_path))
        json_path.write_text(json.dumps(report.as_dict(), indent=2))

    return html_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Produce an Evidently drift report on shifted requests.")
    parser.add_argument("--reference", type=Path, default=DEFAULT_REFERENCE)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--n-samples", type=int, default=300)
    parser.add_argument("--api-url", type=str, default="", help="Optional live API base URL to score shifted requests")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    ref_df = schema.validate(pd.read_csv(args.reference), need_target=False)[schema.FEATURES]
    shifted_df = generate_shifted_requests(n_samples=args.n_samples)

    if args.api_url:
        scored_df = score_via_api(shifted_df, args.api_url)
        scored_df.to_csv(args.out_dir / "shifted_requests.csv", index=False)
        print(
            f"Scored {len(scored_df)} shifted requests via {args.api_url} "
            f"(mean predicted churn={scored_df['predicted_churn_probability'].mean():.3f})"
        )
    else:
        shifted_df.to_csv(args.out_dir / "shifted_requests.csv", index=False)

    html_path = run_evidently(ref_df, shifted_df[schema.FEATURES], args.out_dir)
    print(f"Saved Evidently drift report to {html_path}")


if __name__ == "__main__":
    main()
