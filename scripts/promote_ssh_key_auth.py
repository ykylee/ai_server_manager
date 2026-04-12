#!/usr/bin/env python3
"""Promote hosts from password auth to SSH key auth in the private inventory."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Promote inventory hosts to SSH key auth.")
    parser.add_argument("--inventory", required=True, help="Path to private inventory JSON")
    parser.add_argument(
        "--hosts",
        default="",
        help="Comma-separated host names to promote. Empty means all password-based hosts.",
    )
    parser.add_argument("--private-key", required=True, help="Path to local private key")
    parser.add_argument("--public-key", required=True, help="Path to local public key")
    parser.add_argument(
        "--secret-ref",
        default="",
        help="Optional external secret reference for the SSH key material",
    )
    parser.add_argument(
        "--drop-password",
        action="store_true",
        help="Remove stored login password after promotion",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    inventory_path = Path(args.inventory)
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    selected = {name.strip() for name in args.hosts.split(",") if name.strip()}
    promoted_at = datetime.now(timezone.utc).isoformat()

    for host in inventory.get("hosts", []):
        if selected and host["name"] not in selected:
            continue

        auth = host.setdefault("connection", {}).setdefault("auth", {})
        if auth.get("method") != "password" and not auth.get("bootstrap_password"):
            continue

        auth["method"] = "ssh_key"
        auth["ssh_private_key_path"] = args.private_key
        auth["ssh_public_key_path"] = args.public_key
        auth["secret_ref"] = args.secret_ref or auth.get("secret_ref")
        auth["last_rotated_at"] = promoted_at
        if args.drop_password:
            auth["password"] = None
            auth["bootstrap_password"] = None

        bootstrap = host.setdefault("bootstrap", {})
        bootstrap["ssh_key_exchange_required"] = False
        bootstrap["ssh_key_installed"] = True
        bootstrap["ssh_key_verified"] = True
        bootstrap["ssh_key_installed_at"] = promoted_at

    inventory_path.write_text(
        json.dumps(inventory, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

