"""Locust load test alternative for the churn prediction API."""

import random

from locust import HttpUser, between, task

CUSTOMERS = [
    {
        "tenure_months": 2,
        "monthly_charges": 109.5,
        "contract": "month-to-month",
        "internet_service": "fiber",
        "support_calls": 6,
    },
    {
        "tenure_months": 18,
        "monthly_charges": 68.0,
        "contract": "one-year",
        "internet_service": "dsl",
        "support_calls": 2,
    },
    {
        "tenure_months": 60,
        "monthly_charges": 35.0,
        "contract": "two-year",
        "internet_service": "none",
        "support_calls": 0,
    },
    {
        "tenure_months": 7,
        "monthly_charges": 89.9,
        "contract": "month-to-month",
        "internet_service": "fiber",
        "support_calls": 3,
    },
]


class ChurnApiUser(HttpUser):
    wait_time = between(0.05, 0.2)

    @task(10)
    def predict(self) -> None:
        self.client.post("/predict", json=random.choice(CUSTOMERS))

    @task(1)
    def health(self) -> None:
        self.client.get("/health")
