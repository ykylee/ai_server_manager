#!/usr/bin/env python3
"""Build a normalized private server inventory from the legacy server list."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def infer_role(name: str) -> str:
    lowered = name.lower()
    if "plex" in lowered:
        return "media"
    if "mac" in lowered:
        return "general"
    if "bazzite" in lowered:
        return "lab"
    if "pi" in lowered:
        return "edge"
    if "retro" in lowered:
        return "lab"
    if "n100" in lowered or "n5095" in lowered:
        return "general"
    return "general"


def infer_platform_family(os_name: str) -> str:
    lowered_os = os_name.lower()
    if "macos" in lowered_os or "mac os" in lowered_os or "os x" in lowered_os:
        return "macos"
    if "bazzite" in lowered_os or "fedora" in lowered_os:
        return "linux"
    if "ubuntu" in lowered_os or "debian" in lowered_os or "raspberry pi" in lowered_os:
        return "linux"
    return "unknown"


def infer_tags(name: str, os_name: str) -> list[str]:
    lowered_name = name.lower()
    lowered_os = os_name.lower()
    tags: list[str] = []

    if "ubuntu" in lowered_os:
        tags.append("linux")
        tags.append("ubuntu")
    if "bazzite" in lowered_os:
        tags.append("linux")
        tags.append("bazzite")
        tags.append("fedora_family")
    if "fedora" in lowered_os:
        tags.append("linux")
        tags.append("fedora_family")
    if "macos" in lowered_os or "mac os" in lowered_os or "os x" in lowered_os:
        tags.append("macos")
    if "raspberry pi" in lowered_os:
        tags.append("linux")
        tags.append("raspberry_pi")
    if "mac" in lowered_name:
        tags.append("apple")
    if "plex" in lowered_name:
        tags.append("media")
    if "pi" in lowered_name:
        tags.append("arm")
    if "n5095" in lowered_name:
        tags.append("intel_n5095")
    if "n100" in lowered_name:
        tags.append("intel_n100")
    if "retro" in lowered_name:
        tags.append("retro")

    return sorted(set(tags))


def build_inventory(source: dict[str, dict[str, str]]) -> dict[str, object]:
    hosts = []

    for name, raw in sorted(source.items()):
        os_name = raw.get("os", "unknown")
        role = infer_role(name)
        platform_family = infer_platform_family(os_name)
        user = raw.get("id", "")
        password = raw.get("pw", "")
        host_value = raw.get("ip", "")
        auth_method = "password" if user and password else "pending"
        completeness = "minimal" if user and host_value else "draft"
        hosts.append(
            {
                "name": name,
                "role": role,
                "environment": "homelab",
                "platform": os_name,
                "platform_family": platform_family,
                "tags": infer_tags(name, os_name),
                "registration": {
                    "source": "server_list.json",
                    "completeness": completeness,
                    "required_probe_fields": [
                        "hostname",
                        "os.observed",
                        "os.kernel",
                        "hardware.architecture",
                        "hardware.cpu_model",
                        "hardware.cpu_cores",
                        "hardware.memory_gib",
                        "storage.root_total",
                    ],
                },
                "management": {
                    "transport": "ssh",
                    "change_execution": "ansible",
                    "ansible_groups": sorted(set(["all", role] + infer_tags(name, os_name))),
                    "become": bool(user) and user != "root",
                },
                "connection": {
                    "host": host_value,
                    "user": user,
                    "auth": {
                        "method": auth_method,
                        "password": password or None,
                        "bootstrap_password": password or None,
                        "ssh_private_key_path": None,
                        "ssh_public_key_path": None,
                        "secret_ref": None,
                        "last_rotated_at": None,
                    },
                },
                "spec": {
                    "hostname": None,
                    "os": {
                        "declared": os_name,
                        "observed": None,
                        "kernel": None,
                    },
                    "hardware": {
                        "model_name": None,
                        "model_source": None,
                        "system_vendor": None,
                        "board_name": None,
                        "architecture": None,
                        "cpu_model": None,
                        "cpu_cores": None,
                        "memory_gib": None,
                    },
                    "storage": {
                        "root_mountpoint": None,
                        "root_total": None,
                        "root_used": None,
                        "root_free": None,
                        "root_use_percent": None,
                        "devices": [],
                        "external_volumes": [],
                        "external_ssd_usage": [],
                    },
                },
                "observed_state": {
                    "reachable": None,
                    "last_probe_at": None,
                    "load_average": None,
                    "uptime": None,
                    "failed_services": None,
                    "reboot_required": None,
                },
                "bootstrap": {
                    "ssh_key_exchange_required": True,
                    "ssh_key_installed": False,
                    "ssh_key_verified": False,
                    "ssh_key_installed_at": None,
                },
                "applications": [],
                "services": [],
                "agent_policy": {
                    "read_only_actions": [
                        "health_check",
                        "disk_check",
                        "log_review",
                        "spec_probe",
                    ],
                    "allowed_actions": [
                        "health_check",
                        "package_update",
                        "service_restart",
                        "disk_check",
                        "log_review",
                    ],
                    "change_path": "ansible",
                    "requires_approval": [
                        "reboot",
                        "config_change",
                        "package_remove",
                    ],
                },
            }
        )

    return {
        "schema_version": 3,
        "inventory_kind": "private",
        "defaults": {
            "transport": "ssh",
            "approval_mode": "human-in-the-loop",
            "maintenance_window": "22:00-24:00 Asia/Seoul",
            "change_execution": "ansible",
        },
        "hosts": hosts,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert server_list.json into a normalized agent inventory."
    )
    parser.add_argument("--input", required=True, help="Path to legacy server list JSON")
    parser.add_argument(
        "--output", required=True, help="Path to write the normalized inventory JSON"
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_path = Path(args.input)
    output_path = Path(args.output)

    source = json.loads(input_path.read_text(encoding="utf-8"))
    inventory = build_inventory(source)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(inventory, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
