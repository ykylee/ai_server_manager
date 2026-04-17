#!/usr/bin/env python3
"""Generate a concise server status briefing from the normalized inventory."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a status briefing from inventory.")
    parser.add_argument("--inventory", required=True, help="Path to private inventory JSON")
    parser.add_argument("--markdown-output", required=True, help="Path to write Markdown briefing")
    parser.add_argument("--json-output", required=True, help="Path to write JSON summary")
    return parser.parse_args()


def parse_percent(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return int(str(value).strip().rstrip("%"))
    except ValueError:
        return None


def host_findings(host: dict[str, object]) -> list[str]:
    findings: list[str] = []
    observed = host.get("observed_state", {})
    spec = host.get("spec", {})
    os_spec = spec.get("os", {})
    storage = spec.get("storage", {})
    registration = host.get("registration", {})

    if registration.get("completeness") == "draft":
        findings.append("registration pending")
        return findings

    if not observed.get("reachable"):
        findings.append("ssh unreachable")

    failed_services = observed.get("failed_services")
    if isinstance(failed_services, int) and failed_services > 0:
        label = "service" if failed_services == 1 else "services"
        findings.append(f"{failed_services} failed {label}")

    if observed.get("reboot_required"):
        findings.append("reboot required")

    root_use = parse_percent(storage.get("root_use_percent"))
    if root_use is not None and root_use > 90:
        findings.append(f"root disk high at {root_use}%")
    elif root_use is not None and root_use >= 80:
        findings.append(f"root disk elevated at {root_use}%")

    for volume in storage.get("external_ssd_usage", []) or []:
        external_use = parse_percent(volume.get("use_percent"))
        mountpoint = volume.get("mountpoint") or "/srv/external_ssd"
        if external_use is not None and external_use > 90:
            findings.append(f"{mountpoint} high at {external_use}%")
        elif external_use is not None and external_use >= 80:
            findings.append(f"{mountpoint} elevated at {external_use}%")

    declared = os_spec.get("declared")
    observed_os = os_spec.get("observed")
    if declared and observed_os and declared != observed_os:
        findings.append("declared OS differs from observed OS")

    return findings


def classify_host(host: dict[str, object]) -> str:
    observed = host.get("observed_state", {})
    spec = host.get("spec", {})
    storage = spec.get("storage", {})
    registration = host.get("registration", {})
    root_use = parse_percent(storage.get("root_use_percent"))
    failed_services = observed.get("failed_services")
    declared = spec.get("os", {}).get("declared")
    observed_os = spec.get("os", {}).get("observed")
    external_ssd_usage = storage.get("external_ssd_usage", []) or []

    if registration.get("completeness") == "draft":
        return "pending"

    if not observed.get("reachable"):
        return "critical"
    if isinstance(failed_services, int) and failed_services > 1:
        return "critical"
    if root_use is not None and root_use > 90:
        return "critical"
    for volume in external_ssd_usage:
        external_use = parse_percent(volume.get("use_percent"))
        if external_use is not None and external_use > 90:
            return "critical"
    if declared and observed_os and declared != observed_os:
        return "drifted"
    if observed.get("reboot_required"):
        return "warning"
    if (isinstance(failed_services, int) and failed_services == 1) or (
        root_use is not None and root_use >= 80
    ):
        return "warning"
    for volume in external_ssd_usage:
        external_use = parse_percent(volume.get("use_percent"))
        if external_use is not None and external_use >= 80:
            return "warning"
    return "healthy"


def summarize_host(host: dict[str, object]) -> dict[str, object]:
    spec = host.get("spec", {})
    hardware = spec.get("hardware", {})
    storage = spec.get("storage", {})
    observed = host.get("observed_state", {})
    status = classify_host(host)
    findings = host_findings(host)

    return {
        "name": host.get("name"),
        "role": host.get("role"),
        "status": status,
        "platform": host.get("platform"),
        "application_count": len(host.get("applications", [])),
        "cpu_model": hardware.get("cpu_model"),
        "cpu_cores": hardware.get("cpu_cores"),
        "memory_gib": hardware.get("memory_gib"),
        "root_total": storage.get("root_total"),
        "root_used": storage.get("root_used"),
        "root_free": storage.get("root_free"),
        "root_use_percent": storage.get("root_use_percent"),
        "root_mountpoint": storage.get("root_mountpoint"),
        "external_ssd_usage": storage.get("external_ssd_usage", []),
        "reachable": observed.get("reachable"),
        "failed_services": observed.get("failed_services"),
        "load_average": observed.get("load_average"),
        "uptime": observed.get("uptime"),
        "last_probe_at": observed.get("last_probe_at"),
        "reboot_required": observed.get("reboot_required"),
        "findings": findings,
    }


def format_disk_summary(used: object, total: object, percent: object) -> str:
    if not total:
        return "-"
    return f"{used} / {total} ({percent})"


def format_external_ssd_summary(volumes: list[dict[str, object]]) -> str:
    if not volumes:
        return "-"

    volume = volumes[0]
    mountpoint = volume.get("mountpoint") or "/srv/external_ssd"
    return (
        f"{mountpoint}: {volume.get('used', '?')} / {volume.get('size', '?')} "
        f"({volume.get('use_percent', '?')})"
    )


def build_summary(inventory: dict[str, object]) -> dict[str, object]:
    hosts = [summarize_host(host) for host in inventory.get("hosts", [])]
    counts = Counter(host["status"] for host in hosts)
    top_findings: list[str] = []

    for host in hosts:
        for finding in host["findings"]:
            top_findings.append(f"{host['name']}: {finding}")

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status_counts": {
            "healthy": counts.get("healthy", 0),
            "pending": counts.get("pending", 0),
            "warning": counts.get("warning", 0),
            "critical": counts.get("critical", 0),
            "drifted": counts.get("drifted", 0),
        },
        "top_findings": top_findings,
        "hosts": hosts,
    }


def render_markdown(summary: dict[str, object]) -> str:
    counts = summary["status_counts"]
    lines = [
        "# Server Status Briefing",
        "",
        f"Generated at: `{summary['generated_at']}`",
        "",
        "## Fleet Summary",
        "",
        "| Healthy | Pending | Warning | Critical | Drifted |",
        "| --- | --- | --- | --- | --- |",
        f"| {counts['healthy']} | {counts['pending']} | {counts['warning']} | {counts['critical']} | {counts['drifted']} |",
        "",
    ]

    if summary["top_findings"]:
        lines.append("## Top Findings")
        lines.append("")
        for finding in summary["top_findings"]:
            lines.append(f"- {finding}")
        lines.append("")

    lines.append("## Host Briefs")
    lines.append("")
    lines.append("| Host | Status | Role | Platform | Apps | Failed | Reboot | Root Disk | External SSD | Load |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for host in summary["hosts"]:
        disk = format_disk_summary(host["root_used"], host["root_total"], host["root_use_percent"])
        external_ssd = format_external_ssd_summary(host["external_ssd_usage"])
        reboot = "yes" if host["reboot_required"] else "no"
        lines.append(
            f"| {host['name']} | {host['status']} | {host['role']} | {host['platform']} | {host['application_count']} | {host['failed_services']} | {reboot} | {disk} | {external_ssd} | {host['load_average']} |"
        )
    lines.append("")

    lines.append("## Host Notes")
    lines.append("")
    for host in summary["hosts"]:
        lines.append(f"### {host['name']}")
        lines.append("")
        lines.append(f"- CPU: `{host['cpu_model']}`")
        lines.append(f"- Memory: `{host['memory_gib']} GiB`")
        lines.append(
            f"- Root disk: `{host['root_used']} / {host['root_total']} used ({host['root_use_percent']}, {host['root_free']} free)`"
        )
        lines.append(f"- Root mountpoint: `{host['root_mountpoint']}`")
        if host["external_ssd_usage"]:
            for volume in host["external_ssd_usage"]:
                lines.append(
                    "- External SSD: "
                    f"`{volume.get('mountpoint')} {volume.get('used')} / {volume.get('size')} used "
                    f"({volume.get('use_percent')}, {volume.get('available')} free)`"
                )
        else:
            lines.append("- External SSD: `none`")
        lines.append(f"- Reachable: `{host['reachable']}`")
        lines.append(f"- Failed services: `{host['failed_services']}`")
        lines.append(f"- Reboot required: `{host['reboot_required']}`")
        lines.append(f"- Applications: `{host['application_count']}`")
        lines.append(f"- Load average: `{host['load_average']}`")
        lines.append(f"- Last probe: `{host['last_probe_at']}`")
        if host["findings"]:
            lines.append(f"- Findings: `{'; '.join(host['findings'])}`")
        else:
            lines.append("- Findings: `none`")
        lines.append("")

    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    inventory = json.loads(Path(args.inventory).read_text(encoding="utf-8"))
    summary = build_summary(inventory)

    markdown_path = Path(args.markdown_output)
    json_path = Path(args.json_output)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)

    markdown_path.write_text(render_markdown(summary) + "\n", encoding="utf-8")
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
