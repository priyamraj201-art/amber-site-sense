"""Shelf-light simulator: behaves exactly like the ESP32-C3 firmware (long-polls the server, prints the LED state).

Usage: python firmware/shelf-light/sim.py [--server http://localhost:8000] [--device shelf-light-01] [--key dev-key-01] [--once]
"""
from __future__ import annotations

import argparse
import sys
import time

import httpx


def run(server: str, device: str, key: str, once: bool = False) -> list[dict]:
    seen: list[dict] = []
    url = f"{server.rstrip('/')}/api/devices/{device}/commands"
    print(f"[{device}] polling {url}")
    while True:
        try:
            r = httpx.get(url, params={"wait": 20, "battery": 3.9, "rssi": -58}, headers={"X-Device-Key": key}, timeout=30)
            if r.status_code == 401:
                print(f"[{device}] 401 bad device key"); return seen
            for c in r.json()["commands"]:
                seen.append(c)
                if c["cmd"] == "ack":
                    print(f"[{device}] ACK  (green {c['seconds']}s)")
                else:
                    print(f"[{device}] BLINK {c['color']} {c['seconds']}s  ({c['cmd']}, cmd #{c['id']})")
        except httpx.HTTPError as e:
            print(f"[{device}] offline: {e}; retry in 5 s"); time.sleep(5)
        if once:
            return seen


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default="http://localhost:8000")
    ap.add_argument("--device", default="shelf-light-01")
    ap.add_argument("--key", default="dev-key-01")
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    try:
        run(a.server, a.device, a.key, a.once)
    except KeyboardInterrupt:
        sys.exit(0)
