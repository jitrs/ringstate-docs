# Observability & SRE Preset Attributions & Licenses

The example scripts in `examples/observability/` are clean-room `ringstate` DSL formulations based on standard SRE and cloud-native observability methodologies.

## SRE Multi-Window SLO Burn-Rate Alerting (`sre_slo_burnrate.txt`)

- **Upstream References**:
  - Google SRE Workbook, Chapter 5: *Alerting on SLOs* (B. Beyer, N. R. Murphy, D. K. Rensin, K. Kawahara, S. Thorne; O'Reilly / Google)
  - Sloth (<https://github.com/slok/sloth>, Apache License 2.0)
  - Pyrra (<https://github.com/pyrra-dev/pyrra>, Apache License 2.0)
- **Notes**: Multi-window (`w=5, 30, 60, 360`) error rates, error-budget burn rates, fast/medium/slow burn-rate alerting gates, and service-tier cross-section severity ranking.

## APM RED & USE Monitoring (`apm_red_use.txt`)

- **Upstream References**:
  - Prometheus (<https://github.com/prometheus/prometheus>, Apache License 2.0) & OpenTelemetry (<https://github.com/open-telemetry/opentelemetry-specification>, Apache License 2.0)
  - T. Wilkie (2015), *The RED Method* (Rate, Errors, Duration)
  - B. Gregg (2012), *The USE Method* (Utilization, Saturation, Errors)
- **Notes**: Rolling request rate, error ratio, P50/P95/P99 latency quantiles, EWMA latency baseline deviation, CPU/memory utilization, queue-depth slope, saturation flags, and cluster cross-instance straggler ranking.

## Kubernetes HPA / VPA Capacity Planning (`k8s_hpa_capacity.txt`)

- **Upstream References**:
  - Kubernetes Horizontal Pod Autoscaler & Vertical Pod Autoscaler (<https://github.com/kubernetes/kubernetes>, Apache License 2.0)
  - Prometheus capacity alerting and recording-rule conventions (<https://github.com/prometheus/prometheus>, Apache License 2.0)
- **Notes**: CPU/memory utilization, EWMA + linear `SLOPE` 5-step headroom forecast, rolling P95 utilization (`QUANTILE`), burstiness ratio, high-water saturation streak (`CUMSUM_RESET`), desired-replica proxy, and namespace cross-workload imbalance ranking.
