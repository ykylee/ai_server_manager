#!/usr/bin/env python3
"""Probe application candidates on each host and write discovery results."""

from __future__ import annotations

import argparse
import base64
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path


REMOTE_SCRIPT = r"""
import json
import subprocess

APP_KEYWORDS = (
    "coder",
    "code-server",
    "containerd",
    "docker",
    "gitea",
    "guac",
    "guacamole",
    "jenkins",
    "openclaw",
    "ollama",
    "plex",
    "postgres",
    "tailscale",
    "ttyd",
)

IGNORE_EXACT = {
    "accounts-daemon.service",
    "anacron.service",
    "apparmor.service",
    "apport.service",
    "avahi-daemon.service",
    "blk-availability.service",
    "bluetooth.service",
    "chrony.service",
    "cloud-config.service",
    "cloud-final.service",
    "cloud-init-local.service",
    "cloud-init-main.service",
    "cloud-init-network.service",
    "cloud-init.service",
    "colord.service",
    "cups-browsed.service",
    "dbus.service",
    "dmesg.service",
    "e2scrub_reap.service",
    "finalrd.service",
    "fwupd.service",
    "glamor-test.service",
    "gpu-manager.service",
    "grub-common.service",
    "grub-initrd-fallback.service",
    "lightdm.service",
    "lvm2-monitor.service",
    "ModemManager.service",
    "multipathd.service",
    "NetworkManager-dispatcher.service",
    "NetworkManager-wait-online.service",
    "NetworkManager.service",
    "nfs-blkmap.service",
    "open-iscsi.service",
    "open-vm-tools.service",
    "polkit.service",
    "pollinate.service",
    "cron.service",
    "regenerate_ssh_host_keys.service",
    "rpcbind.service",
    "rpi-eeprom-update.service",
    "rp1-test.service",
    "ssh.service",
    "sshd.service",
    "sshd-keygen.service",
    "sshswitch.service",
    "rsyslog.service",
    "systemd-journald.service",
    "systemd-logind.service",
    "systemd-networkd.service",
    "systemd-networkd-wait-online.service",
    "systemd-resolved.service",
    "systemd-timesyncd.service",
    "systemd-udevd.service",
    "udisks2.service",
    "unattended-upgrades.service",
    "wayvnc-control.service",
    "wpa_supplicant.service",
}

IGNORE_PREFIXES = (
    "apt-",
    "console-",
    "getty",
    "keyboard-",
    "modprobe@",
    "networkd-",
    "serial-getty@",
    "systemd-",
    "user-runtime-dir@",
    "user@",
)


def run(cmd: list[str]) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.stdout


def interesting_service(unit: str) -> bool:
    if not unit.endswith(".service"):
        return False
    if unit in IGNORE_EXACT:
        return False
    if any(unit.startswith(prefix) for prefix in IGNORE_PREFIXES):
        return False
    lowered = unit.lower()
    return any(keyword in lowered for keyword in APP_KEYWORDS)


enabled_raw = run(
    ["systemctl", "list-unit-files", "--type=service", "--state=enabled", "--no-legend", "--plain"]
)
running_raw = run(
    ["systemctl", "list-units", "--type=service", "--state=running", "--no-legend", "--plain"]
)

enabled_units = {
    line.split()[0]
    for line in enabled_raw.splitlines()
    if line.strip() and interesting_service(line.split()[0])
}
running_units = {
    line.split()[0]
    for line in running_raw.splitlines()
    if line.strip() and interesting_service(line.split()[0])
}

services = []
for unit in sorted(enabled_units | running_units):
    show = run(
        [
            "systemctl",
            "show",
            unit,
            "--property=Id,Description,ActiveState,SubState,UnitFileState",
            "--no-pager",
        ]
    )
    props = {}
    for line in show.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            props[key] = value
    services.append(
        {
            "name": unit.removesuffix(".service"),
            "kind": "systemd_service",
            "manager": "systemd",
            "unit": unit,
            "state": props.get("ActiveState") or "unknown",
            "substate": props.get("SubState") or None,
            "enabled": (props.get("UnitFileState") == "enabled"),
            "description": props.get("Description") or None,
        }
    )

containers = []
docker_path = subprocess.run(["sh", "-lc", "command -v docker"], capture_output=True, text=True)
if docker_path.returncode == 0 and docker_path.stdout.strip():
    docker_raw = run(
        [
            "docker",
            "ps",
            "--format",
            "{{.Names}}|{{.Image}}|{{.Status}}",
        ]
    )
    for line in docker_raw.splitlines():
        if not line.strip():
            continue
        name, image, status = (line.split("|", 2) + ["", ""])[:3]
        containers.append(
            {
                "name": name,
                "kind": "docker_container",
                "manager": "docker",
                "container_name": name,
                "image": image,
                "state": "running" if status.startswith("Up") else "unknown",
                "status_text": status,
            }
        )

podman_containers = []
podman_path = subprocess.run(["sh", "-lc", "command -v podman"], capture_output=True, text=True)
if podman_path.returncode == 0 and podman_path.stdout.strip():
    podman_raw = run(
        [
            "podman",
            "ps",
            "--format",
            "{{.Names}}|{{.Image}}|{{.Status}}",
        ]
    )
    for line in podman_raw.splitlines():
        if not line.strip():
            continue
        name, image, status = (line.split("|", 2) + ["", ""])[:3]
        podman_containers.append(
            {
                "name": name,
                "kind": "podman_container",
                "manager": "podman",
                "container_name": name,
                "image": image,
                "state": "running" if status.startswith("Up") else "unknown",
                "status_text": status,
            }
        )

flatpak_apps = []
flatpak_path = subprocess.run(["sh", "-lc", "command -v flatpak"], capture_output=True, text=True)
if flatpak_path.returncode == 0 and flatpak_path.stdout.strip():
    flatpak_raw = run(
        [
            "flatpak",
            "list",
            "--app",
            "--columns=application,name,version,origin",
        ]
    )
    for line in flatpak_raw.splitlines():
        if not line.strip():
            continue
        app_id, name, version, origin = (line.split("\t") + ["", "", "", ""])[:4]
        flatpak_apps.append(
            {
                "name": name or app_id,
                "kind": "flatpak_app",
                "manager": "flatpak",
                "app_id": app_id,
                "display_name": name or None,
                "version": version or None,
                "origin": origin or None,
                "state": "installed",
            }
        )

print(json.dumps({"applications": services + containers + podman_containers + flatpak_apps}))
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
    parser = argparse.ArgumentParser(description="Probe application candidates on inventory hosts.")
    parser.add_argument("--inventory", required=True, help="Path to private inventory JSON")
    parser.add_argument("--output", required=True, help="Path to write application probe JSON")
    parser.add_argument(
        "--timeout", type=int, default=15, help="SSH connect and command timeout in seconds"
    )
    return parser.parse_args()


def extract_json_object(output: str) -> str:
    start = output.find("{")
    end = output.rfind("}")
    if start == -1 or end == -1 or end < start:
        return ""
    return output[start : end + 1]


def shell_single_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def probe_host(host: dict[str, object], timeout: int) -> dict[str, object]:
    connection = host["connection"]
    auth = connection["auth"]
    user = str(connection.get("user", ""))
    target = str(connection.get("host", ""))
    auth_method = str(auth.get("method", ""))

    if not user or not target:
        return {
            "name": host["name"],
            "host": target,
            "reachable": False,
            "returncode": None,
            "stderr": "",
            "stdout": "",
            "skipped": True,
            "skip_reason": "missing connection host or user",
        }

    if auth_method not in {"ssh_key", "password"}:
        return {
            "name": host["name"],
            "host": target,
            "reachable": False,
            "returncode": None,
            "stderr": "",
            "stdout": "",
            "skipped": True,
            "skip_reason": f"unsupported probe auth method: {auth_method}",
        }

    script_b64 = base64.b64encode((REMOTE_SCRIPT + "\n").encode("utf-8")).decode("ascii")
    remote_command = "sh -lc " + shell_single_quote(f"printf %s {script_b64} | base64 -d | python3 -")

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
        "host": target,
        "reachable": result.returncode == 0,
        "returncode": result.returncode,
        "stderr": result.stderr.strip(),
        "stdout": result.stdout.strip(),
    }

    if result.returncode == 0:
        json_str = extract_json_object(result.stdout)
        if json_str:
            try:
                payload = json.loads(json_str)
                record["applications"] = payload.get("applications", [])
                record["reachable"] = True
            except json.JSONDecodeError as exc:
                record["reachable"] = False
                record["parse_error"] = str(exc)
        else:
            record["reachable"] = False
            record["parse_error"] = "no JSON object found in output"
    return record


def main() -> int:
    args = parse_args()
    inventory_path = Path(args.inventory)
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    results = [probe_host(host, args.timeout) for host in inventory.get("hosts", [])]
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inventory": args.inventory,
        "results": results,
    }
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
