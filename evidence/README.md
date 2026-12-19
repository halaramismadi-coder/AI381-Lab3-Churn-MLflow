# Lab 5 verification • 19 December 2026

## Monitoring and scaling

Grafana [confirmed](grafana.txt) its Prometheus connection. The [four panels](http://localhost:3000/d/ai381-churn-api-lab5?from=1797687120000&to=1797687360000) cover prediction and health request rates, server p95, API error fraction and the prediction histogram. The [Prometheus snapshot](prometheus.json) includes the four query results, SLI, target count, alert series and rule health. Use the saved snapshot if the live time range has expired.

The [60-user run](gateway-k6.txt) through Envoy lasted two minutes from approximately 16:32:44 Amman time. The [HPA trace](gateway-scaling.txt) starts before the run at one replica. CPU rose to 183% of the requested 100m against a 50% target. Kubernetes raised the replica count to 3, 4 and then 5. [All five became ready](peak.txt). One new pod restarted. The 15-second HPA policy limits each upward step to two pods.

Prometheus recorded [pending](pending.json) from 13:33:07 UTC and then [firing](firing.json) with estimated two-minute p95 of 2.123 s. The threshold is 200 ms for one minute. This is a local alert demonstration without an external notification receiver.

## Performance

Of 4,320 requests, 2,588 succeeded with a probability and 1,732 failed. Client p95 was 3.67 s. Both k6 thresholds failed (under 500 ms and under 5% failures). The app's error panel measured zero errors among instrumented requests. Client-side failures can occur before FastAPI records a status. Use both measurements when judging availability.

Scaling reacted after a delay while requests were already queueing. For a subsequent capacity experiment, warm multiple replicas before the ramp and compare readiness times, CPU throttling and gateway errors. Keep the same thresholds.

The earlier [interrupted attempt](k6.txt), [scaling observations](scaling.txt) and [metrics](interrupted-prometheus.json) include an Envoy restart and port-forward failures. Exclude that attempt from throughput comparisons.

[Envoy logs](envoy.txt) account for every failed request. Of 1,732 upstream HTTP 503s, 1,725 were connection refusals and seven were terminated connections. FastAPI could not count those as its own HTTP responses. Monitor gateway response codes alongside application errors.

After stress, CPU dropped to 7% but Metrics Server became unavailable under WSL memory pressure. The deployment was manually restored to one replica with the HPA configuration unchanged. This run demonstrates automatic scale-out only.

## Recovery check

With one ready replica, a [30-second single-user check](recovery.txt) passed both original thresholds across 423 requests, with zero failures and 34.64 ms client p95. Grafana returned all four panels after recovery. The two-minute Prometheus window still showed a pending alert at the subsequent check. This short check measures light traffic only.

## Final discovery check

The original snapshots predate the discovery fix. The chart also scraped annotated API pods through its generic kubernetes-pods job. This could inflate aggregate request rates and bucket counts. Use k6 and Envoy for the recorded request totals. The standalone configuration now excludes only churn-api pods in churn-ml from the generic job, retaining the dedicated 15-second scrape.

## Post-deployment verification

[Final checks](final-readiness.json) capture the successful CI and training runs, deployed image, Argo CD status, Metrics Server, Gateway, four Grafana queries and the exact 200 ms bucket. The initial alert was pending. After 40 successful follow-up predictions, Prometheus reported a two-minute p95 of 40.7 ms with no active alerts. This check does not replace the stress results above or establish 30-day compliance.
