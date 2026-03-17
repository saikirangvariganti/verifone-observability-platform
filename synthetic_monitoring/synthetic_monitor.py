"""
Synthetic Monitoring Script — simulates payment transactions and pushes
results to Prometheus Pushgateway. Validates payment API availability
and measures response times.
"""

import time
import random
import json
import socket
import argparse
from datetime import datetime, timezone
from urllib.request import urlopen, Request
from urllib.error import URLError

# Prometheus pushgateway client
from prometheus_client import CollectorRegistry, Gauge, push_to_gateway


# --- Configuration ---
PAYMENT_API_URL = "http://payment_simulator:8080"
PUSHGATEWAY_URL = "pushgateway:9091"
LOGSTASH_HOST = "logstash"
LOGSTASH_PORT = 5044

EMEA_COUNTRIES = ["GB", "DE", "FR", "IT", "ES", "NL", "PL", "AE", "ZA", "NG"]
CARD_PREFIXES = {"visa": "4", "mastercard": "5", "amex": "3"}


def check_endpoint(url: str, timeout: int = 10) -> dict:
    """Check an HTTP endpoint and return response time and status."""
    start = time.time()
    try:
        req = Request(url, method="GET")
        resp = urlopen(req, timeout=timeout)
        elapsed = time.time() - start
        return {
            "url": url,
            "status_code": resp.status,
            "response_time_seconds": round(elapsed, 4),
            "healthy": resp.status == 200,
        }
    except (URLError, ConnectionError, TimeoutError) as e:
        elapsed = time.time() - start
        return {
            "url": url,
            "status_code": 0,
            "response_time_seconds": round(elapsed, 4),
            "healthy": False,
            "error": str(e),
        }


def generate_payment_log() -> dict:
    """Generate a synthetic payment transaction log entry."""
    country = random.choice(EMEA_COUNTRIES)
    card_type = random.choice(list(CARD_PREFIXES.keys()))
    card_prefix = CARD_PREFIXES[card_type]

    processing_start = int(time.time() * 1000)
    processing_duration = random.randint(30, 2000)

    # Response codes: 00=approved, 05=declined, 51=insufficient funds
    if random.random() < 0.985:
        response_code = "00"
    elif random.random() < 0.7:
        response_code = "05"
    else:
        response_code = "51"

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "transaction_id": f"TXN-{random.randint(100000000, 999999999)}",
        "merchant_id": f"MRC-{random.randint(10000, 99999)}",
        "merchant_country": country,
        "amount_cents": random.randint(100, 500000),
        "currency": "GBP" if country == "GB" else "EUR",
        "card_pan_masked": f"{card_prefix}{'*' * 11}{random.randint(1000, 9999)}",
        "response_code": response_code,
        "processing_start_ms": processing_start,
        "processing_end_ms": processing_start + processing_duration,
        "gateway_id": f"GW-EMEA-{random.randint(1, 5):02d}",
    }


def send_log_to_logstash(log_entry: dict, host: str, port: int) -> bool:
    """Send a JSON log entry to Logstash via TCP."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        sock.connect((host, port))
        payload = json.dumps(log_entry) + "\n"
        sock.sendall(payload.encode("utf-8"))
        sock.close()
        return True
    except (ConnectionError, TimeoutError, OSError):
        return False


def push_synthetic_metrics(results: list):
    """Push synthetic monitoring results to Prometheus Pushgateway."""
    registry = CollectorRegistry()

    response_time = Gauge(
        "synthetic_payment_response_time_seconds",
        "Synthetic monitor response time",
        ["endpoint"],
        registry=registry,
    )
    health_status = Gauge(
        "synthetic_payment_health",
        "Synthetic monitor health (1=healthy, 0=unhealthy)",
        ["endpoint"],
        registry=registry,
    )

    for result in results:
        endpoint = result["url"].split("/")[-1] or "root"
        response_time.labels(endpoint=endpoint).set(result["response_time_seconds"])
        health_status.labels(endpoint=endpoint).set(1 if result["healthy"] else 0)

    try:
        push_to_gateway(PUSHGATEWAY_URL, job="synthetic_monitor", registry=registry)
        print("[SYNTHETIC] Pushed metrics to Pushgateway")
    except Exception as e:
        print(f"[SYNTHETIC] Failed to push metrics: {e}")


def run_monitoring_cycle(num_logs: int = 10):
    """Run one full monitoring cycle: health checks + log generation."""
    print(f"\n[SYNTHETIC] --- Cycle at {datetime.now(timezone.utc).isoformat()} ---")

    # 1. Health checks
    endpoints = [
        f"{PAYMENT_API_URL}/health",
        f"{PAYMENT_API_URL}/metrics",
    ]
    results = []
    for url in endpoints:
        result = check_endpoint(url)
        status = "OK" if result["healthy"] else "FAIL"
        print(f"  [{status}] {url} — {result['response_time_seconds']}s")
        results.append(result)

    # 2. Push synthetic metrics
    push_synthetic_metrics(results)

    # 3. Generate and send payment logs
    sent = 0
    for _ in range(num_logs):
        log = generate_payment_log()
        if send_log_to_logstash(log, LOGSTASH_HOST, LOGSTASH_PORT):
            sent += 1
    print(f"  [LOGS] Sent {sent}/{num_logs} payment logs to Logstash")

    return results


def main():
    parser = argparse.ArgumentParser(description="Payment Synthetic Monitor")
    parser.add_argument("--interval", type=int, default=30, help="Seconds between cycles")
    parser.add_argument("--logs-per-cycle", type=int, default=10, help="Payment logs per cycle")
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    args = parser.parse_args()

    print("[SYNTHETIC] Payment Synthetic Monitor starting")
    print(f"  API: {PAYMENT_API_URL}")
    print(f"  Pushgateway: {PUSHGATEWAY_URL}")
    print(f"  Logstash: {LOGSTASH_HOST}:{LOGSTASH_PORT}")
    print(f"  Interval: {args.interval}s")

    if args.once:
        run_monitoring_cycle(args.logs_per_cycle)
        return

    while True:
        try:
            run_monitoring_cycle(args.logs_per_cycle)
        except Exception as e:
            print(f"[SYNTHETIC] Error in cycle: {e}")
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
