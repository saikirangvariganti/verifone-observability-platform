"""
Tests for the payment gateway simulator and synthetic monitoring scripts.
Validates metric generation, log format, and alert rule syntax.
"""

import json
import os
import sys
import unittest
import yaml

# Add parent paths for imports
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, os.path.join(PROJECT_DIR, "synthetic_monitoring"))


class TestPaymentSimulator(unittest.TestCase):
    """Tests for the payment simulator metrics generation."""

    def test_simulate_transaction_runs(self):
        """Verify that simulate_transaction() executes without error."""
        from payment_simulator import simulate_transaction
        # Should not raise
        simulate_transaction()

    def test_transaction_metrics_increment(self):
        """Verify that transaction counters increment after simulation."""
        from payment_simulator import TRANSACTION_COUNTER, simulate_transaction

        # Get initial total
        initial = sum(
            sample.value
            for metric in TRANSACTION_COUNTER.collect()
            for sample in metric.samples
            if sample.name == "payment_transactions_total"
        )

        # Simulate 100 transactions
        for _ in range(100):
            simulate_transaction()

        updated = sum(
            sample.value
            for metric in TRANSACTION_COUNTER.collect()
            for sample in metric.samples
            if sample.name == "payment_transactions_total"
        )

        self.assertEqual(updated - initial, 100)

    def test_queue_depth_gauge(self):
        """Verify queue depth gauge can be set."""
        from payment_simulator import QUEUE_DEPTH
        QUEUE_DEPTH.set(500)
        self.assertEqual(QUEUE_DEPTH._value._value, 500)


class TestSyntheticMonitor(unittest.TestCase):
    """Tests for the synthetic monitoring scripts."""

    def test_generate_payment_log_structure(self):
        """Verify payment log has all required fields."""
        from synthetic_monitor import generate_payment_log

        log = generate_payment_log()
        required_fields = [
            "timestamp", "transaction_id", "merchant_id",
            "merchant_country", "amount_cents", "currency",
            "card_pan_masked", "response_code",
            "processing_start_ms", "processing_end_ms", "gateway_id",
        ]
        for field in required_fields:
            self.assertIn(field, log, f"Missing field: {field}")

    def test_payment_log_transaction_id_format(self):
        """Verify transaction ID follows TXN-XXXXXXXXX format."""
        from synthetic_monitor import generate_payment_log

        log = generate_payment_log()
        self.assertTrue(log["transaction_id"].startswith("TXN-"))
        self.assertEqual(len(log["transaction_id"]), 13)  # TXN- + 9 digits

    def test_payment_log_country_is_emea(self):
        """Verify merchant country is from the EMEA list."""
        from synthetic_monitor import generate_payment_log, EMEA_COUNTRIES

        for _ in range(50):
            log = generate_payment_log()
            self.assertIn(log["merchant_country"], EMEA_COUNTRIES)

    def test_payment_log_response_codes(self):
        """Verify response codes are valid."""
        from synthetic_monitor import generate_payment_log

        valid_codes = {"00", "05", "51"}
        for _ in range(100):
            log = generate_payment_log()
            self.assertIn(log["response_code"], valid_codes)

    def test_processing_duration_positive(self):
        """Verify processing duration is always positive."""
        from synthetic_monitor import generate_payment_log

        for _ in range(50):
            log = generate_payment_log()
            duration = log["processing_end_ms"] - log["processing_start_ms"]
            self.assertGreater(duration, 0)


class TestPrometheusAlertRules(unittest.TestCase):
    """Validate Prometheus alert rules YAML syntax and structure."""

    def setUp(self):
        self.rules_path = os.path.join(PROJECT_DIR, "prometheus", "alert_rules.yml")

    def test_alert_rules_yaml_valid(self):
        """Verify alert_rules.yml is valid YAML."""
        with open(self.rules_path, "r") as f:
            data = yaml.safe_load(f)
        self.assertIsNotNone(data)

    def test_alert_rules_have_groups(self):
        """Verify alert rules contain groups."""
        with open(self.rules_path, "r") as f:
            data = yaml.safe_load(f)
        self.assertIn("groups", data)
        self.assertGreater(len(data["groups"]), 0)

    def test_all_alerts_have_required_fields(self):
        """Verify each alert has alert name, expr, labels, annotations."""
        with open(self.rules_path, "r") as f:
            data = yaml.safe_load(f)

        for group in data["groups"]:
            for rule in group["rules"]:
                self.assertIn("alert", rule, f"Rule missing 'alert' name in group {group['name']}")
                self.assertIn("expr", rule, f"Alert {rule.get('alert', '?')} missing 'expr'")
                self.assertIn("labels", rule, f"Alert {rule['alert']} missing 'labels'")
                self.assertIn("severity", rule["labels"], f"Alert {rule['alert']} missing 'severity' label")
                self.assertIn("annotations", rule, f"Alert {rule['alert']} missing 'annotations'")

    def test_payment_slo_alerts_exist(self):
        """Verify key payment SLO alerts are defined."""
        with open(self.rules_path, "r") as f:
            data = yaml.safe_load(f)

        alert_names = set()
        for group in data["groups"]:
            for rule in group["rules"]:
                alert_names.add(rule["alert"])

        expected_alerts = [
            "PaymentSuccessRateBelowSLO",
            "PaymentLatencyP99High",
            "PaymentQueueDepthHigh",
            "PaymentErrorRateSpike",
            "PaymentServiceDown",
        ]
        for alert in expected_alerts:
            self.assertIn(alert, alert_names, f"Missing expected alert: {alert}")


class TestPrometheusConfig(unittest.TestCase):
    """Validate Prometheus configuration."""

    def test_prometheus_config_valid(self):
        """Verify prometheus.yml is valid YAML."""
        config_path = os.path.join(PROJECT_DIR, "prometheus", "prometheus.yml")
        with open(config_path, "r") as f:
            data = yaml.safe_load(f)
        self.assertIn("scrape_configs", data)

    def test_payment_simulator_scrape_target(self):
        """Verify payment_simulator is a scrape target."""
        config_path = os.path.join(PROJECT_DIR, "prometheus", "prometheus.yml")
        with open(config_path, "r") as f:
            data = yaml.safe_load(f)

        job_names = [sc["job_name"] for sc in data["scrape_configs"]]
        self.assertIn("payment_simulator", job_names)


class TestDockerCompose(unittest.TestCase):
    """Validate Docker Compose file structure."""

    def test_docker_compose_valid(self):
        """Verify docker-compose.yml is valid YAML."""
        compose_path = os.path.join(PROJECT_DIR, "docker-compose.yml")
        with open(compose_path, "r") as f:
            data = yaml.safe_load(f)
        self.assertIn("services", data)

    def test_all_services_present(self):
        """Verify all required services are defined."""
        compose_path = os.path.join(PROJECT_DIR, "docker-compose.yml")
        with open(compose_path, "r") as f:
            data = yaml.safe_load(f)

        required_services = [
            "elasticsearch", "logstash", "kibana",
            "prometheus", "pushgateway", "grafana",
            "payment_simulator",
        ]
        for svc in required_services:
            self.assertIn(svc, data["services"], f"Missing service: {svc}")


class TestGrafanaDashboard(unittest.TestCase):
    """Validate Grafana dashboard JSON."""

    def test_dashboard_json_valid(self):
        """Verify dashboard JSON is parseable."""
        dashboard_path = os.path.join(
            PROJECT_DIR, "grafana", "dashboards", "payment_observability.json"
        )
        with open(dashboard_path, "r") as f:
            data = json.load(f)
        self.assertIn("panels", data)

    def test_dashboard_has_10_panels(self):
        """Verify dashboard has at least 10 panels."""
        dashboard_path = os.path.join(
            PROJECT_DIR, "grafana", "dashboards", "payment_observability.json"
        )
        with open(dashboard_path, "r") as f:
            data = json.load(f)
        self.assertGreaterEqual(len(data["panels"]), 10)


if __name__ == "__main__":
    unittest.main()
