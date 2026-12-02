import argparse
import csv
import json
import logging
from pathlib import Path
from urllib.parse import urlparse

import requests

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


def load_runbooks(file_path):
    """Load runbook records from a JSON file."""
    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError("Runbook JSON must contain a list.")

    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"Runbook entry {index} must be an object.")

        for field in ("project", "name", "url"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(
                    f"Runbook entry {index} has a missing or invalid {field}."
                )

    return data


def validate_url(url):
    """Check whether a URL has a valid HTTP or HTTPS structure."""
    try:
        parsed = urlparse(url)

        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.hostname)
        )
    except ValueError:
        return False


def check_runbook(runbook, timeout=5):
    """Check one runbook URL and return its validation result."""
    url = runbook["url"]

    result = {
        "project": runbook["project"],
        "name": runbook["name"],
        "url": url,
        "http_status": None,
        "result": "FAILED",
        "details": ""
    }

    if not validate_url(url):
        result["details"] = "Invalid URL format"
        return result

    try:
        response = requests.get(
            url,
            timeout=timeout,
            allow_redirects=True
        )

        result["http_status"] = response.status_code

        if response.status_code < 400:
            result["result"] = "VALID"
            result["details"] = "URL accessible"
        else:
            result["details"] = "HTTP error"

    except requests.exceptions.Timeout:
        result["details"] = "Request timed out"

    except requests.exceptions.SSLError:
        result["details"] = "SSL certificate error"

    except requests.exceptions.ConnectionError:
        result["details"] = "Connection failed"

    except requests.exceptions.RequestException as error:
        result["details"] = f"Request failed: {error}"

    return result


def validate_all(runbooks):
    """Validate all runbooks."""
    results = []

    for runbook in runbooks:
        logger.info("Checking: %s", runbook["name"])
        results.append(check_runbook(runbook))

    return results


def generate_reports(results):
    """Generate CSV and JSON reports."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    csv_path = OUTPUT_DIR / "runbook_report.csv"
    json_path = OUTPUT_DIR / "runbook_report.json"

    fields = [
        "project",
        "name",
        "url",
        "http_status",
        "result",
        "details"
    ]

    with open(csv_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4)

    return csv_path, json_path


def main():
    parser = argparse.ArgumentParser(
        description="Automated DevOps Runbook Validator"
    )

    parser.add_argument(
        "--input",
        default=str(BASE_DIR / "runbooks.json"),
        help="Path to runbook JSON"
    )

    args = parser.parse_args()

    try:
        runbooks = load_runbooks(args.input)
        results = validate_all(runbooks)

        csv_path, json_path = generate_reports(results)

        valid = sum(r["result"] == "VALID" for r in results)
        failed = len(results) - valid

        print("\n========== RUNBOOK VALIDATION REPORT ==========")
        print(f"Total runbooks : {len(results)}")
        print(f"Valid          : {valid}")
        print(f"Failed         : {failed}")
        print("-----------------------------------------------")

        for result in results:
            print(
                f'{result["project"]} | '
                f'{result["name"]} | '
                f'{result["result"]} | '
                f'{result["details"]}'
            )

        print("-----------------------------------------------")
        print(f"CSV report : {csv_path}")
        print(f"JSON report: {json_path}")

    except (OSError, json.JSONDecodeError, ValueError) as error:
        logger.error("Validation failed: %s", error)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
