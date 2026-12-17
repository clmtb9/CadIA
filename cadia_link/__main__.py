"""Standalone Windows user-session agent entry point: ``python -m cadia_link``."""

from __future__ import annotations

import argparse
import os
import platform
import time
from pathlib import Path

from cadia_link import CadIALink
from cadia_link.transport import FilePluginTransport


def default_bridge_dir() -> Path:
    configured = os.environ.get("CADIA_BRIDGE_DIR")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[1] / "phase3" / "transport" / "live_bridge"


def run_agent(
    api_url: str,
    device_id: str,
    bridge_dir: Path,
    poll_interval: float = 0.25,
    max_cycles: int | None = None,
) -> int:
    link = CadIALink(api_base_url=api_url)
    transport = FilePluginTransport(bridge_dir)
    paired = link.pair(device_id)
    if paired.get("status") != "paired":
        print(f"[CadIA Link] Échec d'appairage: {paired}", flush=True)
        return 1
    hello = link.hello(cadwork_version="2025 build 533", embedded_python="3.12.7")
    if hello.get("status") != "connected":
        print(f"[CadIA Link] Échec hello: {hello}", flush=True)
        return 1
    print(
        f"[CadIA Link] Connecté à {api_url} (device={device_id}, dossier={bridge_dir})",
        flush=True,
    )
    cycles = 0
    while max_cycles is None or cycles < max_cycles:
        link.relay_once(transport)
        cycles += 1
        if max_cycles is None or cycles < max_cycles:
            time.sleep(poll_interval)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Agent local de session CadIA Link")
    parser.add_argument(
        "--api-url",
        default=os.environ.get("CADIA_API_URL", "http://127.0.0.1:8000"),
    )
    parser.add_argument(
        "--device-id",
        default=os.environ.get("CADIA_DEVICE_ID", f"win-{platform.node() or 'local'}"),
    )
    parser.add_argument("--bridge-dir", type=Path, default=default_bridge_dir())
    parser.add_argument("--once", action="store_true", help="Exécute un seul cycle puis quitte")
    args = parser.parse_args()
    return run_agent(
        api_url=args.api_url,
        device_id=args.device_id,
        bridge_dir=args.bridge_dir,
        max_cycles=1 if args.once else None,
    )


if __name__ == "__main__":
    raise SystemExit(main())
