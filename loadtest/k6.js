import http from "k6/http";
import { check, sleep } from "k6";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8080";
const INCLUDE_ERRORS = __ENV.INCLUDE_ERRORS === "true";

export const options = {
  stages: [
    { duration: "15s", target: 15 },
    { duration: "45s", target: 40 },
    { duration: "45s", target: 60 },
    { duration: "15s", target: 0 },
  ],
  thresholds: {
    http_req_failed: ["rate<0.05"],
    http_req_duration: ["p(95)<500"],
  },
};

const CUSTOMERS = [
  {
    tenure_months: 2,
    monthly_charges: 109.5,
    contract: "month-to-month",
    internet_service: "fiber",
    support_calls: 6,
  },
  {
    tenure_months: 18,
    monthly_charges: 68.0,
    contract: "one-year",
    internet_service: "dsl",
    support_calls: 2,
  },
  {
    tenure_months: 60,
    monthly_charges: 35.0,
    contract: "two-year",
    internet_service: "none",
    support_calls: 0,
  },
  {
    tenure_months: 7,
    monthly_charges: 89.9,
    contract: "month-to-month",
    internet_service: "fiber",
    support_calls: 3,
  },
];

export default function () {
  const sendInvalid = INCLUDE_ERRORS && Math.random() < 0.05;
  const payload = sendInvalid
    ? { tenure_months: 5, contract: "invalid-plan" }
    : CUSTOMERS[Math.floor(Math.random() * CUSTOMERS.length)];

  const res = http.post(`${BASE_URL}/predict`, JSON.stringify(payload), {
    headers: { "Content-Type": "application/json" },
  });

  if (!sendInvalid) {
    check(res, {
      "status is 200": (r) => r.status === 200,
      "has churn_probability": (r) => r.json("churn_probability") !== undefined,
    });
  }

  sleep(0.05);
}
