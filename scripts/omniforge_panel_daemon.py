#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from legionforge.display.panel_daemon import Neptune4ProPanelDaemon, PanelDaemonConfig


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="OmniForge Neptune 4 Pro panel daemon.")
    parser.add_argument("--serial-port", default="/dev/ttyS1")
    parser.add_argument("--baudrate", type=int, default=115200)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7125)
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument("--poll-sleep", type=float, default=0.05)
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    daemon = Neptune4ProPanelDaemon(
        config=PanelDaemonConfig(
            serial_port=args.serial_port,
            baudrate=args.baudrate,
            moonraker_host=args.host,
            moonraker_port=args.port,
            moonraker_timeout_s=args.timeout,
            poll_sleep_s=args.poll_sleep,
        )
    )
    daemon.run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
