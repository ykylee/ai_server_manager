#!/usr/bin/env python3
"""Merge probe results into the private server inventory."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Merge probe results into inventory.")
    parser.add_argument("--inventory", required=True, help="Path to private inventory JSON")
    parser.add_argument("--probe", required=True, help="Path to probe result JSON")
    return parser.parse_args()


def parse_memory_gib(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return round(int(value) / 1024 / 1024, 1)
    except (TypeError, ValueError):
        return None


def parse_disk(value: str | None) -> dict[str, str | None]:
    if not value:
        return {
            "root_total": None,
            "root_used": None,
            "root_free": None,
            "root_use_percent": None,
        }

    parts = value.split("|")
    if len(parts) != 4:
        return {
            "root_total": None,
            "root_used": None,
            "root_free": None,
            "root_use_percent": None,
        }

    total, used, free, percent = parts
    return {
        "root_total": total,
        "root_used": used,
        "root_free": free,
        "root_use_percent": percent,
    }


def merge(inventory: dict[str, object], probe: dict[str, object]) -> dict[str, object]:
    results_by_name = {item["name"]: item for item in probe.get("results", [])}

    for host in inventory.get("hosts", []):
        result = results_by_name.get(host["name"])
        if not result:
            continue

        observed_state = host.setdefault("observed_state", {})
        observed_state["reachable"] = bool(result.get("reachable"))
        observed_state["last_probe_at"] = probe.get("generated_at")

        if not result.get("reachable"):
            continue

        specs = result.get("specs", {})
        disk = parse_disk(specs.get("disk_root"))

        spec = host.setdefault("spec", {})
        os_spec = spec.setdefault("os", {})
        hardware = spec.setdefault("hardware", {})
        storage = spec.setdefault("storage", {})

        spec["hostname"] = specs.get("hostname") or host["name"]
        os_spec["declared"] = os_spec.get("declared") or host.get("platform")
        os_spec["observed"] = specs.get("os_pretty")
        os_spec["kernel"] = specs.get("kernel")

        hardware["architecture"] = specs.get("arch")
        hardware["cpu_model"] = specs.get("cpu_model") or None
        hardware["cpu_cores"] = int(specs["cpu_cores"]) if str(specs.get("cpu_cores", "")).isdigit() else None
        hardware["memory_gib"] = parse_memory_gib(specs.get("mem_total_kb"))

        storage.update(disk)

        observed_state["load_average"] = specs.get("loadavg")
        observed_state["uptime"] = specs.get("uptime")
        failed_services = specs.get("failed_services")
        observed_state["failed_services"] = int(failed_services) if str(failed_services).isdigit() else None

        if specs.get("os_pretty"):
            host["platform"] = specs["os_pretty"]
        host.setdefault("registration", {})["completeness"] = "probed"

    inventory["schema_version"] = max(int(inventory.get("schema_version", 1)), 2)
    return inventory


def main() -> int:
    args = parse_args()
    inventory_path = Path(args.inventory)
    probe_path = Path(args.probe)

    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    probe = json.loads(probe_path.read_text(encoding="utf-8"))
    merged = merge(inventory, probe)

    inventory_path.write_text(
        json.dumps(merged, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
