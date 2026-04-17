#!/usr/bin/env python3
"""Probe SSH access and collect host specs from the private inventory."""

from __future__ import annotations

import argparse
import base64
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path


REMOTE_SCRIPT = r"""
set -e
HOSTNAME="$(hostname 2>/dev/null || true)"
KERNEL="$(uname -r 2>/dev/null || true)"
ARCH="$(uname -m 2>/dev/null || true)"
UPTIME="$(uptime 2>/dev/null || true)"
OS_PRETTY="$(. /etc/os-release 2>/dev/null && printf '%s' "${PRETTY_NAME:-}" || true)"
CPU_MODEL="$(awk -F: '/model name/ {gsub(/^[ \t]+/, "", $2); print $2; exit}' /proc/cpuinfo 2>/dev/null || true)"
if [ -z "$CPU_MODEL" ]; then
  CPU_MODEL="$(awk -F: '/Hardware/ {gsub(/^[ \t]+/, "", $2); print $2; exit}' /proc/cpuinfo 2>/dev/null || true)"
fi
if [ -z "$CPU_MODEL" ]; then
  CPU_MODEL="$(lscpu 2>/dev/null | awk -F: '/Model name/ {gsub(/^[ \t]+/, "", $2); print $2; exit}' || true)"
fi
if [ -z "$CPU_MODEL" ] && [ -r /proc/device-tree/model ]; then
  CPU_MODEL="$(tr -d '\000' </proc/device-tree/model 2>/dev/null || true)"
fi
CPU_CORES="$(nproc 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || true)"
MEM_KB="$(awk '/MemTotal/ {print $2; exit}' /proc/meminfo 2>/dev/null || true)"
DISK_ROOT="$(python3 - <<'PY'
import subprocess

def read_df(path: str) -> dict[str, str] | None:
    result = subprocess.run(
        ["df", "-hP", path],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if len(lines) < 2:
        return None
    parts = lines[1].split()
    if len(parts) < 6:
        return None
    return {
        "filesystem": parts[0],
        "total": parts[1],
        "used": parts[2],
        "free": parts[3],
        "percent": parts[4],
        "mountpoint": parts[5],
    }

def to_bytes(size: str) -> float:
    suffixes = {
        "K": 1024,
        "M": 1024**2,
        "G": 1024**3,
        "T": 1024**4,
        "P": 1024**5,
    }
    value = size.strip()
    if not value:
        return 0
    if value[-1].isdigit():
        try:
            return float(value)
        except ValueError:
            return 0
    try:
        return float(value[:-1]) * suffixes.get(value[-1].upper(), 1)
    except ValueError:
        return 0

candidates = [entry for entry in [read_df("/"), read_df("/sysroot"), read_df("/var")] if entry]
chosen = candidates[0] if candidates else None
for candidate in candidates:
    if chosen is None:
        chosen = candidate
        continue
    chosen_size = to_bytes(chosen["total"])
    candidate_size = to_bytes(candidate["total"])
    # On ostree/immutable systems, "/" may be a tiny overlay while /sysroot or /var reflects real storage.
    if candidate_size > chosen_size:
        chosen = candidate

if chosen:
    print(
        f'{chosen["total"]}|{chosen["used"]}|{chosen["free"]}|{chosen["percent"]}|{chosen["mountpoint"]}'
    )
PY
)"
FAILED_SERVICES="$(systemctl --failed --no-legend 2>/dev/null | wc -l | tr -d ' ' || true)"
LOADAVG="$(cat /proc/loadavg 2>/dev/null | awk '{print $1" "$2" "$3}' || true)"
DMI_PRODUCT_NAME="$(cat /sys/devices/virtual/dmi/id/product_name 2>/dev/null || true)"
DMI_SYS_VENDOR="$(cat /sys/devices/virtual/dmi/id/sys_vendor 2>/dev/null || true)"
DMI_BOARD_NAME="$(cat /sys/devices/virtual/dmi/id/board_name 2>/dev/null || true)"
DT_MODEL="$(tr -d '\000' </sys/firmware/devicetree/base/model 2>/dev/null || true)"
REBOOT_REQUIRED="false"
if [ -f /var/run/reboot-required ] || [ -f /run/reboot-required ]; then
  REBOOT_REQUIRED="true"
fi
LSBLK_JSON="$(lsblk -J -b -o NAME,KNAME,PKNAME,TYPE,TRAN,MODEL,SERIAL,SIZE,FSTYPE,LABEL,MOUNTPOINT,UUID 2>/dev/null || printf '{"blockdevices":[]}')"
MOUNTS_JSON="$(findmnt -J -b -o SOURCE,TARGET,FSTYPE,OPTIONS 2>/dev/null || printf '{"filesystems":[]}')"
EXTERNAL_SSD_USAGE="$(python3 - <<'PY'
import json
import subprocess

entries = []
result = subprocess.run(
    ["df", "-h", "/srv/external_ssd"],
    capture_output=True,
    text=True,
)
if result.returncode == 0:
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if len(lines) >= 2:
        parts = lines[1].split()
        if len(parts) >= 6:
            entries.append(
                {
                    "filesystem": parts[0],
                    "size": parts[1],
                    "used": parts[2],
                    "available": parts[3],
                    "use_percent": parts[4],
                    "mountpoint": parts[5],
                }
            )
print(json.dumps(entries))
PY
)"
printf '{'
printf '"hostname":%s,' "$(printf '%s' "$HOSTNAME" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"os_pretty":%s,' "$(printf '%s' "$OS_PRETTY" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"kernel":%s,' "$(printf '%s' "$KERNEL" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"arch":%s,' "$(printf '%s' "$ARCH" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"uptime":%s,' "$(printf '%s' "$UPTIME" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"cpu_model":%s,' "$(printf '%s' "$CPU_MODEL" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"cpu_cores":%s,' "$(printf '%s' "$CPU_CORES" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"mem_total_kb":%s,' "$(printf '%s' "$MEM_KB" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"disk_root":%s,' "$(printf '%s' "$DISK_ROOT" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"failed_services":%s,' "$(printf '%s' "$FAILED_SERVICES" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"loadavg":%s,' "$(printf '%s' "$LOADAVG" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"dmi_product_name":%s,' "$(printf '%s' "$DMI_PRODUCT_NAME" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"dmi_sys_vendor":%s,' "$(printf '%s' "$DMI_SYS_VENDOR" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"dmi_board_name":%s,' "$(printf '%s' "$DMI_BOARD_NAME" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"dt_model":%s,' "$(printf '%s' "$DT_MODEL" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"
printf '"reboot_required":%s,' "$REBOOT_REQUIRED"
printf '"lsblk":%s,' "$LSBLK_JSON"
printf '"mounts":%s,' "$MOUNTS_JSON"
printf '"external_ssd_usage":%s' "$EXTERNAL_SSD_USAGE"
printf '}'
"""


EXPECT_TEMPLATE = r"""
set timeout {timeout}
log_user 1
spawn ssh -tt -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout={timeout} {user}@{host} {remote_command}
expect {{
  "*yes/no*" {{ send "yes\r"; exp_continue }}
  "*assword:" {{
    send "{password}\r"
    exp_continue
  }}
  timeout {{ puts "PROBE_TIMEOUT"; exit 124 }}
  eof
}}
catch wait result
set exit_status [lindex $result 3]
exit $exit_status
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Probe servers from a private inventory.")
    parser.add_argument("--inventory", required=True, help="Path to private inventory JSON")
    parser.add_argument("--output", required=True, help="Path to write probe result JSON")
    parser.add_argument(
        "--timeout", type=int, default=12, help="SSH connect and command timeout in seconds"
    )
    return parser.parse_args()


def run_probe(host: dict[str, object], timeout: int) -> dict[str, object]:
    connection = host["connection"]
    auth = connection["auth"]
    user = str(connection["user"])
    target = str(connection["host"])
    auth_method = str(auth.get("method", ""))
    if not user or not target:
        return {
            "name": host["name"],
            "role": host.get("role", ""),
            "host": target,
            "user": user,
            "reachable": False,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "skipped": True,
            "skip_reason": "missing connection host or user",
        }
    if auth_method not in {"password", "ssh_key"}:
        return {
            "name": host["name"],
            "role": host.get("role", ""),
            "host": target,
            "user": user,
            "reachable": False,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "skipped": True,
            "skip_reason": f"unsupported probe auth method: {auth_method}",
        }

    script_b64 = base64.b64encode((REMOTE_SCRIPT + "\n").encode("utf-8")).decode("ascii")
    remote_command = "sh -lc " + shell_single_quote(f"printf %s {script_b64} | base64 -d | sh")
    if auth_method == "ssh_key":
        cmd = [
            "ssh",
            "-T",
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=no",
            "-o",
            "UserKnownHostsFile=/dev/null",
            "-o",
            f"ConnectTimeout={timeout}",
        ]
        if auth.get("ssh_private_key_path"):
            cmd.extend(["-i", str(auth["ssh_private_key_path"])])
        cmd.append(f"{user}@{target}")
        cmd.append(remote_command)
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
        )
    else:
        password = str(auth.get("password", ""))
        expect_script = EXPECT_TEMPLATE.format(
            timeout=timeout,
            user=user,
            host=target,
            remote_command=remote_command,
            password=password.replace("\\", "\\\\").replace('"', '\\"'),
        )

        result = subprocess.run(
            ["expect", "-c", expect_script],
            capture_output=True,
            text=True,
        )

    record: dict[str, object] = {
        "name": host["name"],
        "role": host.get("role", ""),
        "host": target,
        "user": user,
        "reachable": result.returncode == 0,
        "returncode": result.returncode,
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip(),
    }

    if result.returncode == 0:
        try:
            record["specs"] = json.loads(extract_json_object(result.stdout))
            record["reachable"] = True
        except json.JSONDecodeError as exc:
            record["reachable"] = False
            record["parse_error"] = str(exc)
    return record


def extract_json_object(output: str) -> str:
    start = output.find("{")
    end = output.rfind("}")
    if start == -1 or end == -1 or end < start:
        return ""
    return output[start : end + 1]


def shell_single_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def main() -> int:
    args = parse_args()
    inventory_path = Path(args.inventory)
    output_path = Path(args.output)

    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    hosts = inventory.get("hosts", [])

    results = [run_probe(host, args.timeout) for host in hosts]
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inventory": str(inventory_path),
        "results": results,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
