# Verifone Observability Platform

End-to-end observability stack for payment system monitoring, built with the **ELK Stack** (Elasticsearch, Logstash, Kibana), **Prometheus**, and **Grafana**.

Demonstrates enterprise monitoring capabilities for payment gateway platforms processing high-volume transactions across EMEA regions.

## Architecture

```
┌─────────────────┐     ┌──────────┐     ┌───────────────┐
│  Payment        │────▶│ Logstash │────▶│ Elasticsearch │
│  Transaction    │     │ (parse   │     │ (store & index│
│  Logs           │     │  enrich) │     │  payment logs)│
└─────────────────┘     └──────────┘     └───────┬───────┘
                                                  │
┌─────────────────┐     ┌──────────┐     ┌───────▼───────┐
│  Payment        │────▶│Prometheus│────▶│   Grafana     │
│  Simulator      │     │ (scrape  │     │ (dashboards   │
│  (metrics)      │     │  & alert)│     │  & SLO views) │
└─────────────────┘     └──────────┘     └───────────────┘
                              │
┌─────────────────┐     ┌─────▼────┐
│  Synthetic      │────▶│Pushgateway│
│  Monitor        │     │          │
└─────────────────┘     └──────────┘
```

## Components

| Component | Purpose | Port |
|-----------|---------|------|
| **Elasticsearch** | Stores and indexes payment transaction logs | 9200 |
| **Logstash** | Parses, enriches, and routes payment logs (card network detection, region classification, response code mapping) | 5044 |
| **Kibana** | Log exploration and search UI | 5601 |
| **Prometheus** | Metrics collection and alerting engine | 9090 |
| **Pushgateway** | Receives synthetic monitoring metrics | 9091 |
| **Grafana** | Dashboards for payment SLOs, latency, throughput, and errors | 3000 |
| **Payment Simulator** | Generates realistic payment metrics (success rates, latency histograms, queue depth) | 8080 |

## Grafana Dashboard Panels (10)

1. Transaction Success Rate gauge (SLO: 99.5%)
2. Transaction Throughput (TPS) time series
3. Active Payment Queue Depth
4. P50/P95/P99 Transaction Latency
5. Error Rate by Type (pie chart)
6. Transactions by Card Network
7. Transactions by EMEA Region
8. Payment Service Uptime
9. Elasticsearch Log Ingestion Rate
10. Synthetic Monitor Response Time

## Prometheus Alert Rules

- **PaymentSuccessRateBelowSLO** — triggers when success rate drops below 99.5%
- **PaymentLatencyP99High** — triggers when p99 latency exceeds 2 seconds
- **PaymentQueueDepthHigh** — triggers when queue depth exceeds 1000
- **PaymentErrorRateSpike** — triggers when error rate exceeds 1%
- **PaymentServiceDown** — triggers when payment gateway is unreachable
- **ElasticsearchClusterRed** — triggers on ES cluster health RED
- **PrometheusStorageAlmostFull** — triggers at 85% storage usage

## Logstash Pipeline Features

- JSON log ingestion via TCP
- EMEA region classification from merchant country codes
- Card network detection from masked PAN prefix (Visa/Mastercard/Amex)
- Transaction status classification from response codes
- Processing duration calculation
- Sensitive field removal (PCI-DSS awareness)

## Quick Start

```bash
# Start the full stack
docker-compose up -d

# View Grafana dashboards
open http://localhost:3000  # admin / verifone-demo

# View Prometheus targets
open http://localhost:9090/targets

# View Kibana
open http://localhost:5601

# Run synthetic monitoring (optional, outside Docker)
pip install -r requirements.txt
python synthetic_monitoring/synthetic_monitor.py --once
```

## Run Tests

```bash
pip install pyyaml prometheus-client
python -m pytest tests/ -v
```

## Tech Stack

- **ELK Stack 8.12** — Elasticsearch, Logstash, Kibana
- **Prometheus 2.50** + Alertmanager
- **Grafana 10.3**
- **Python 3.11** — payment simulator + synthetic monitoring
- **Docker Compose** — local development environment
