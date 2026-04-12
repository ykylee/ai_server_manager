#!/usr/bin/env python3
"""Render a Markdown report from probe results."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def format_mem_gb(mem_total_kb: str) -> str:
    try:
        return f"{int(mem_total_kb) / 1024 / 1024:.1f} GiB"
    except (TypeError, ValueError):
        return "unknown"


def format_disk(disk_root: str) -> str:
    if not disk_root:
        return "unknown"
    parts = disk_root.split("|")
    if len(parts) != 4:
        return disk_root
    total, used, avail, percent = parts
    return f"{used} / {total} used ({percent}, {avail} free)"


def build_report(payload: dict[str, object]) -> str:
    lines = [
        "# Server Probe Report",
        "",
        f"Generated at: `{payload.get('generated_at', 'unknown')}`",
        "",
    ]

    for result in payload.get("results", []):
        name = result.get("name", "unknown")
        role = result.get("role", "unknown")
        host = result.get("host", "unknown")
        reachable = result.get("reachable", False)
        lines.append(f"## {name}")
        lines.append("")
        lines.append(f"- Role: `{role}`")
        lines.append(f"- Address: `{host}`")
        lines.append(f"- SSH access: `{'ok' if reachable else 'failed'}`")

        if reachable and "specs" in result:
            specs = result["specs"]
            lines.append(f"- Hostname: `{specs.get('hostname', 'unknown')}`")
            lines.append(f"- OS: `{specs.get('os_pretty', 'unknown')}`")
            lines.append(f"- Kernel: `{specs.get('kernel', 'unknown')}`")
            lines.append(f"- Architecture: `{specs.get('arch', 'unknown')}`")
            lines.append(f"- CPU: `{specs.get('cpu_model', 'unknown')}`")
            lines.append(f"- CPU cores: `{specs.get('cpu_cores', 'unknown')}`")
            lines.append(f"- Memory: `{format_mem_gb(specs.get('mem_total_kb', ''))}`")
            lines.append(f"- Root disk: `{format_disk(specs.get('disk_root', ''))}`")
            lines.append(f"- Failed services: `{specs.get('failed_services', 'unknown')}`")
            lines.append(f"- Load average: `{specs.get('loadavg', 'unknown')}`")
            lines.append(f"- Uptime: `{specs.get('uptime', 'unknown')}`")
        else:
            if result.get("stderr"):
                lines.append(f"- Error: `{result['stderr']}`")
            elif result.get("stdout"):
                lines.append(f"- Output: `{result['stdout']}`")
            if result.get("parse_error"):
                lines.append(f"- Parse error: `{result['parse_error']}`")

        lines.append("")

    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render probe results to Markdown.")
    parser.add_argument("--input", required=True, help="Path to probe result JSON")
    parser.add_argument("--output", required=True, help="Path to report Markdown")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    report = build_report(payload)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
