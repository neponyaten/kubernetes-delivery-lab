import json
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from app.server import UPSTREAM_PATHS, route


SERVICES = Path(__file__).resolve().parents[1] / "services"


def config_for(service):
    return json.loads((SERVICES / service / "service.json").read_text(encoding="utf-8"))


class RouteTests(unittest.TestCase):
    def test_downstream_routes_match_gateway_configuration(self):
        for service, path in UPSTREAM_PATHS.items():
            with self.subTest(service=service):
                config = config_for(service)
                status, result = route(config, path)
                self.assertEqual(status, 200)
                self.assertEqual(result, {"service": service, "data": config["data"]})

    def test_health_and_unknown_paths(self):
        for service in ("gateway", *UPSTREAM_PATHS):
            with self.subTest(service=service):
                config = config_for(service)
                self.assertEqual(route(config, "/health"), (200, {"service": service, "status": "ok"}))
                self.assertEqual(route(config, "/unknown")[0], 404)

    def test_gateway_aggregates_all_four_services(self):
        def response_for(item):
            service, _ = item
            return service, config_for(service)["data"]

        with patch("app.server.load_upstream", side_effect=response_for):
            status, result = route(config_for("gateway"), "/summary")
        self.assertEqual(status, 200)
        self.assertEqual(result["data"], {service: config_for(service)["data"] for service in UPSTREAM_PATHS})

    def test_gateway_reports_failed_dependency(self):
        with patch("app.server.load_upstream", side_effect=URLError("offline")):
            status, result = route(config_for("gateway"), "/summary")
        self.assertEqual(status, 503)
        self.assertEqual(result["error"], "upstream unavailable")
