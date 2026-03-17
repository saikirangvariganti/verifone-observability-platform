"""
Payment Gateway Simulator — exposes Prometheus metrics for transaction
monitoring. Simulates realistic payment processing with variable latency,
success/failure rates, and queue depth.
"""

import random
import time
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST,
)

# --- Prometheus Metrics ---

TRANSACTION_COUNTER = Counter(
    "payment_transactions_total",
    "Total payment transactions processed",
    ["status", "card_network", "region"],
)

TRANSACTION_DURATION = Histogram(
    "payment_transaction_duration_seconds",
    "Payment transaction processing duration in seconds",
    buckets=[0.05, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0],
)

QUEUE_DEPTH = Gauge(
    "payment_queue_depth",
    "Current payment processing queue depth",
)

ERROR_COUNTER = Counter(
    "payment_errors_total",
    "Payment errors by type",
    ["error_type"],
)

ACTIVE_CONNECTIONS = Gauge(
    "payment_active_connections",
    "Number of active payment gateway connections",
)

# --- Constants ---

CARD_NETWORKS = ["visa", "mastercard", "amex", "other"]
CARD_WEIGHTS = [0.45, 0.35, 0.12, 0.08]

REGIONS = ["emea-west", "emea-east", "emea-mena-africa"]
REGION_WEIGHTS = [0.55, 0.25, 0.20]

ERROR_TYPES = ["timeout", "insufficient_funds", "card_declined", "network_error", "fraud_detected"]
ERROR_WEIGHTS = [0.15, 0.35, 0.25, 0.15, 0.10]


def simulate_transaction():
    """Simulate a single payment transaction with realistic characteristics."""
    card_network = random.choices(CARD_NETWORKS, weights=CARD_WEIGHTS, k=1)[0]
    region = random.choices(REGIONS, weights=REGION_WEIGHTS, k=1)[0]

    # Simulate processing duration (most transactions fast, some slow)
    if random.random() < 0.05:
        # 5% of transactions are slow (simulates downstream latency)
        duration = random.uniform(1.5, 4.0)
    else:
        duration = random.uniform(0.05, 0.8)

    TRANSACTION_DURATION.observe(duration)

    # Determine success/failure (99.2% success rate baseline)
    if random.random() < 0.992:
        TRANSACTION_COUNTER.labels(
            status="success",
            card_network=card_network,
            region=region,
        ).inc()
    else:
        TRANSACTION_COUNTER.labels(
            status="error",
            card_network=card_network,
            region=region,
        ).inc()
        error_type = random.choices(ERROR_TYPES, weights=ERROR_WEIGHTS, k=1)[0]
        ERROR_COUNTER.labels(error_type=error_type).inc()


def transaction_generator():
    """Background thread that continuously generates synthetic transactions."""
    while True:
        # Variable transaction rate: 5-20 TPS
        batch_size = random.randint(5, 20)
        for _ in range(batch_size):
            simulate_transaction()

        # Update queue depth (fluctuates around 50-200)
        current_depth = max(0, QUEUE_DEPTH._value._value + random.randint(-30, 30))
        QUEUE_DEPTH.set(max(10, min(current_depth, 800)))

        # Update active connections
        ACTIVE_CONNECTIONS.set(random.randint(50, 200))

        time.sleep(1)


class MetricsHandler(BaseHTTPRequestHandler):
    """HTTP handler that serves Prometheus metrics and a simple health check."""

    def do_GET(self):
        if self.path == "/metrics":
            output = generate_latest()
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPE_LATEST)
            self.end_headers()
            self.wfile.write(output)
        elif self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status": "healthy", "service": "payment-gateway-simulator"}')
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        """Suppress default request logging to reduce noise."""
        pass


def main():
    # Initialize queue depth
    QUEUE_DEPTH.set(100)
    ACTIVE_CONNECTIONS.set(100)

    # Start background transaction generator
    generator_thread = threading.Thread(target=transaction_generator, daemon=True)
    generator_thread.start()
    print("[SIMULATOR] Payment transaction generator started")

    # Start HTTP server for metrics
    server = HTTPServer(("0.0.0.0", 8080), MetricsHandler)
    print("[SIMULATOR] Metrics server listening on :8080")
    print("[SIMULATOR] Endpoints: /metrics, /health")
    server.serve_forever()


if __name__ == "__main__":
    main()
