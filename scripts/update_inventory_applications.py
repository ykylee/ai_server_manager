#!/usr/bin/env python3
"""Merge application probe results into the private inventory."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


DEPENDENCY_PARENTS = {
    "containerd": "docker",
    "guacd": "guacamole",
    "guac-postgres": "guacamole",
    "bamboo-dev-postgres": "bamboo-dev-gitea",
}

EXCLUDED_APP_NAMES = {
    "filelight",
    "firefox",
    "flatseal",
    "gear lever",
    "gwenview",
    "haruna",
    "kcalc",
    "kontainer",
    "okular",
    "primehack",
    "protonplus",
    "protontricks",
    "retroarch",
    "warehouse",
    "xemu",
}

EXCLUDED_APP_ID_PREFIXES = (
    "app.xemu.xemu",
    "com.github.tchx84.flatseal",
    "com.supermodel3.supermodel",
    "com.vysp3r.protonplus",
    "io.github.denysmb.kontainer",
    "io.github.flattool.warehouse",
    "io.github.shiiion.primehack",
    "it.mijorus.gearlever",
    "net.kuribo64.melonds",
    "org.dolphinemu.dolphin-emu",
    "org.kde.",
    "org.libretro.retroarch",
    "org.mozilla.firefox",
    "org.ppsspp.ppsspp",
    "org.scummvm.scummvm",
)

EXCLUDED_NAME_KEYWORDS = (
    "browser",
    "emulator",
    "game",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Merge application probe results into inventory.")
    parser.add_argument("--inventory", required=True, help="Path to private inventory JSON")
    parser.add_argument("--probe", required=True, help="Path to application probe JSON")
    return parser.parse_args()


def canonicalize_app(app: dict[str, object]) -> dict[str, object]:
    cloned = dict(app)
    name = str(cloned.get("name", ""))

    if name.startswith("code-server@"):
        cloned["name"] = "code-server"
    elif name == "snap.plexmediaserver.plexmediaserver":
        cloned["name"] = "plexmediaserver"
    elif name == "snap.tailscale.tailscaled":
        cloned["name"] = "tailscale"
    elif name == "snap.cups.cupsd":
        cloned["name"] = "cups"
    elif name == "snap.cups.cups-browsed":
        cloned["name"] = "cups-browsed"

    return cloned


def should_track_app(app: dict[str, object]) -> bool:
    name = str(app.get("name", "")).strip().lower()
    display_name = str(app.get("display_name", "")).strip().lower()
    app_id = str(app.get("app_id", "")).strip().lower()

    if name in EXCLUDED_APP_NAMES:
        return False
    if any(keyword in name for keyword in EXCLUDED_NAME_KEYWORDS):
        return False
    if any(keyword in display_name for keyword in EXCLUDED_NAME_KEYWORDS):
        return False
    if any(app_id.startswith(prefix) for prefix in EXCLUDED_APP_ID_PREFIXES):
        return False

    return True


def collapse_representatives(applications: list[dict[str, object]]) -> list[dict[str, object]]:
    normalized = [canonicalize_app(app) for app in applications]
    filtered = [app for app in normalized if should_track_app(app)]
    names = {str(app.get("name", "")) for app in filtered}
    collapsed: list[dict[str, object]] = []

    for app in filtered:
        name = str(app.get("name", ""))
        parent = DEPENDENCY_PARENTS.get(name)
        if parent and parent in names:
            continue
        collapsed.append(app)

    return sorted(collapsed, key=lambda item: (str(item.get("manager", "")), str(item.get("name", ""))))


def merge(inventory: dict[str, object], probe: dict[str, object]) -> dict[str, object]:
    results_by_name = {item["name"]: item for item in probe.get("results", [])}

    for host in inventory.get("hosts", []):
        result = results_by_name.get(host["name"])
        if not result or not result.get("reachable"):
            continue

        applications = []
        for app in collapse_representatives(result.get("applications", [])):
            app["discovery"] = {
                "source": "probe",
                "last_seen_at": probe.get("generated_at"),
            }
            applications.append(app)

        host["applications"] = applications

    inventory["schema_version"] = max(int(inventory.get("schema_version", 1)), 2)
    return inventory


def main() -> int:
    args = parse_args()
    inventory_path = Path(args.inventory)
    probe_path = Path(args.probe)

    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    probe = json.loads(probe_path.read_text(encoding="utf-8"))
    merged = merge(inventory, probe)
    inventory_path.write_text(json.dumps(merged, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
