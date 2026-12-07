import json
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen


EXPECTED_FIELDS = {
    "catalog": {"sku", "title"},
    "inventory": {"sku", "available"},
    "pricing": {"sku", "amount", "currency"},
    "shipping": {"method", "days"},
}


def check_summary(base_url):
    with urlopen(f"{base_url.rstrip('/')}/summary", timeout=4) as response:
        summary = json.load(response)
    if summary.get("service") != "gateway" or set(summary.get("data", {})) != set(EXPECTED_FIELDS):
        raise ValueError(f"Expected a response from gateway and all four upstream services: {summary}")
    for service, fields in EXPECTED_FIELDS.items():
        records = summary["data"][service]
        if not records or any(not fields.issubset(record) for record in records):
            raise ValueError(f"Missing fields in {service} response: {records}")
    return summary


if __name__ == "__main__":
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
    deadline = time.monotonic() + 20
    while True:
        try:
            print(json.dumps(check_summary(base_url)))
            break
        except (URLError, TimeoutError, ValueError) as error:
            if time.monotonic() >= deadline:
                raise SystemExit(f"Smoke test failed: {error}") from error
            time.sleep(1)
