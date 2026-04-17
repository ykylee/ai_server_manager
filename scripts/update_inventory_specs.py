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


def normalized_string(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    collapsed = " ".join(value.replace("\x00", " ").split())
    if not collapsed:
        return None
    if collapsed.lower() == "default string":
        return None
    return collapsed


def infer_model_name(specs: dict[str, object]) -> tuple[str | None, str | None]:
    dt_model = normalized_string(specs.get("dt_model"))
    product_name = normalized_string(specs.get("dmi_product_name"))
    sys_vendor = normalized_string(specs.get("dmi_sys_vendor"))
    board_name = normalized_string(specs.get("dmi_board_name"))

    if dt_model:
        return dt_model, "device_tree"
    if product_name and sys_vendor and sys_vendor.lower() not in product_name.lower():
        if board_name and board_name != product_name:
            return f"{sys_vendor} {product_name} ({board_name})", "dmi"
        return f"{sys_vendor} {product_name}", "dmi"
    if product_name and board_name and board_name != product_name:
        return f"{product_name} ({board_name})", "dmi"
    if product_name:
        return product_name, "dmi"
    return None, None


def parse_disk(value: str | None) -> dict[str, str | None]:
    if not value:
        return {
            "root_mountpoint": None,
            "root_total": None,
            "root_used": None,
            "root_free": None,
            "root_use_percent": None,
        }

    parts = value.split("|")
    if len(parts) not in {4, 5}:
        return {
            "root_mountpoint": None,
            "root_total": None,
            "root_used": None,
            "root_free": None,
            "root_use_percent": None,
        }

    total, used, free, percent = parts[:4]
    mountpoint = parts[4] if len(parts) == 5 else "/"
    return {
        "root_mountpoint": mountpoint,
        "root_total": total,
        "root_used": used,
        "root_free": free,
        "root_use_percent": percent,
    }


def flatten_blockdevices(
    devices: list[dict[str, object]] | None,
    *,
    parent_name: str | None = None,
    inherited_transport: str | None = None,
    inherited_model: str | None = None,
    inherited_serial: str | None = None,
) -> list[dict[str, object]]:
    flattened: list[dict[str, object]] = []

    for device in devices or []:
        name = device.get("name")
        transport = device.get("tran") or inherited_transport
        model = device.get("model") or inherited_model
        serial = device.get("serial") or inherited_serial
        entry = {
            "name": name,
            "path": f"/dev/{name}" if name else None,
            "type": device.get("type"),
            "transport": transport,
            "model": model.strip() if isinstance(model, str) else model,
            "serial": serial.strip() if isinstance(serial, str) else serial,
            "size_bytes": device.get("size"),
            "fstype": device.get("fstype"),
            "label": device.get("label"),
            "mountpoint": device.get("mountpoint"),
            "uuid": device.get("uuid"),
            "parent_name": device.get("pkname") or parent_name,
        }
        flattened.append(entry)
        flattened.extend(
            flatten_blockdevices(
                device.get("children"),
                parent_name=name if isinstance(name, str) else parent_name,
                inherited_transport=transport,
                inherited_model=model,
                inherited_serial=serial,
            )
        )

    return flattened


def build_external_volumes(devices: list[dict[str, object]]) -> list[dict[str, object]]:
    external_volumes: list[dict[str, object]] = []
    seen: set[str] = set()

    for device in devices:
        name = str(device.get("name") or "")
        device_type = str(device.get("type") or "")
        transport = str(device.get("transport") or "")
        mountpoint = device.get("mountpoint")
        fstype = device.get("fstype")

        if transport not in {"usb", "nvme"}:
            continue
        if mountpoint in ("/", "/boot", "/boot/efi"):
            continue
        if device_type not in {"part", "disk"}:
            continue
        if not fstype and not mountpoint:
            continue
        if name in seen:
            continue

        seen.add(name)
        external_volumes.append(
            {
                "name": device.get("name"),
                "path": device.get("path"),
                "transport": device.get("transport"),
                "model": device.get("model"),
                "serial": device.get("serial"),
                "size_bytes": device.get("size_bytes"),
                "fstype": device.get("fstype"),
                "label": device.get("label"),
                "mountpoint": device.get("mountpoint"),
                "uuid": device.get("uuid"),
                "parent_name": device.get("parent_name"),
            }
        )

    return external_volumes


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
        lsblk = specs.get("lsblk", {})
        devices = flatten_blockdevices(lsblk.get("blockdevices", [])) if isinstance(lsblk, dict) else []
        external_volumes = build_external_volumes(devices)

        spec = host.setdefault("spec", {})
        os_spec = spec.setdefault("os", {})
        hardware = spec.setdefault("hardware", {})
        storage = spec.setdefault("storage", {})
        model_name, model_source = infer_model_name(specs)

        spec["hostname"] = specs.get("hostname") or host["name"]
        os_spec["declared"] = os_spec.get("declared") or host.get("platform")
        os_spec["observed"] = specs.get("os_pretty")
        os_spec["kernel"] = specs.get("kernel")

        hardware["model_name"] = model_name
        hardware["model_source"] = model_source
        hardware["system_vendor"] = normalized_string(specs.get("dmi_sys_vendor"))
        hardware["board_name"] = normalized_string(specs.get("dmi_board_name"))
        hardware["hw_model"] = model_name
        hardware["architecture"] = specs.get("arch")
        hardware["cpu_model"] = specs.get("cpu_model") or None
        hardware["cpu_cores"] = int(specs["cpu_cores"]) if str(specs.get("cpu_cores", "")).isdigit() else None
        hardware["memory_gib"] = parse_memory_gib(specs.get("mem_total_kb"))

        storage.update(disk)
        storage["devices"] = devices
        storage["external_volumes"] = external_volumes
        storage["external_ssd_usage"] = specs.get("external_ssd_usage", [])

        observed_state["load_average"] = specs.get("loadavg")
        observed_state["uptime"] = specs.get("uptime")
        observed_state["reboot_required"] = bool(specs.get("reboot_required"))
        failed_services = specs.get("failed_services")
        observed_state["failed_services"] = int(failed_services) if str(failed_services).isdigit() else None

        if specs.get("os_pretty"):
            host["platform"] = specs["os_pretty"]
        host.setdefault("registration", {})["completeness"] = "probed"

    inventory["schema_version"] = max(int(inventory.get("schema_version", 1)), 3)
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
