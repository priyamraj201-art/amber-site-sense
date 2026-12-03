"""MCP smoke test (§15): start the stdio MCP server as a client would (Claude Desktop / any MCP host),
list tools, call every tool, validate the envelope, and report latency per tool.

Usage: python scripts/mcp_smoke.py            (stdio; fresh DB in output/mcp_smoke.db)
       python scripts/mcp_smoke.py --http URL (streamable HTTP, e.g. http://localhost:8000/mcp/;
                                              sends AMBER_MCP_TOKEN as a bearer token if set)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

from app.envelope import Envelope  # noqa: E402

CALLS = [
    ("expected_arrivals", {}),
    ("expected_arrivals", {"gate_id": "GATE-1"}),
    ("vehicle_status", {"delivery_id_or_plate": "DEL-2211"}),
    ("vehicle_status", {"delivery_id_or_plate": "KY01AB1234"}),
    ("confirm_vehicle_match", {"read_id": 999999, "delivery_id": "DEL-2211"}),
    ("find_material", {"query": "BV2401"}),
    ("find_material", {"query": "AHU-3 dampers"}),
    ("find_material", {"query": "purple elephant gearbox"}),
    ("where_does_this_go", {"carton_code": "KYC1:BV2401"}),
    ("locate", {"carton_code": "DM0401"}),
    ("delivery_status", {"delivery_id": "DEL-2211"}),
    ("report_damage", {"carton_code": "BF1201", "note": "corner crushed"}),
    ("verify_equipment", {"serial_or_tag": "CH-2"}),
    ("verify_equipment", {"serial_or_tag": "CH-2", "serial": "CH2-SN-77801"}),
    ("verify_equipment", {"serial_or_tag": "CH-2", "serial": "CH2-SN-77810"}),
    ("list_open_alerts", {}),
    ("post_supervisor_alert", {"role_id": "SUP-L2", "zone_id": "Z-L2", "type": "blocked_aisle", "note": "pallet in aisle 2"}),
    ("evidence_pack", {"delivery_id": "DEL-2211"}),
    ("open_camera", {"camera": "cctv 2"}),
    ("open_camera", {"camera": "purple camera"}),
    ("play_clip", {"camera": "gate 1", "offset_s": 12.4}),
    ("play_clip", {"what": "truck"}),
    ("show_on_map", {"item": "BV2401"}),
    ("show_on_map", {"item": "valves"}),
    ("search_everything", {"query": "did the ferguson stuff come"}),
    ("site_summary", {}),
    ("site_summary", {"level": 3}),
    ("explain_alert", {"id": "1"}),
    ("item_history", {"item": "AHU-3 dampers"}),
    ("notify_role", {"role": "the L3 supervisor", "message": "hoist blocked"}),
]
EXPECTED_TOOLS = 20


async def run(http: str | None) -> dict:
    results = []
    if http:
        from mcp.client.streamable_http import streamablehttp_client

        tok = os.getenv("AMBER_MCP_TOKEN", "")
        cm = streamablehttp_client(http, headers={"Authorization": f"Bearer {tok}"} if tok else None)
    else:
        env = {**os.environ, "AMBER_DB": str(ROOT / "output" / "mcp_smoke.db"),
               "AMBER_MOCK_DIR": str(ROOT / "output" / "mcp_smoke_mock"), "PYTHONPATH": str(ROOT)}
        cm = stdio_client(StdioServerParameters(command=sys.executable, args=["-m", "app.mcp_server"], env=env, cwd=str(ROOT)))
    async with cm as streams:
        read, write = streams[0], streams[1]
        async with ClientSession(read, write) as s:
            await s.initialize()
            tools = (await s.list_tools()).tools
            names = sorted(t.name for t in tools)
            print(f"{len(names)} tools: {', '.join(names)}")
            for name, args in CALLS:
                t0 = time.perf_counter()
                r = await s.call_tool(name, args)
                wall = (time.perf_counter() - t0) * 1000
                text = r.content[0].text if r.content else "{}"
                try:
                    raw = json.loads(text)
                    e = Envelope.model_validate(raw)
                    valid, status, ans = True, e.status, e.answer
                    lat, cost, nh = e.model_info.latency_ms, e.model_info.cost_usd, e.needs_human
                    nsrc = len(e.sources)
                except Exception as ex:  # noqa: BLE001
                    valid, status, ans, lat, cost, nh, nsrc = False, "INVALID", f"{ex} :: {text[:200]}", 0, 0, False, 0
                ui = valid and "ui_action" in (raw.get("data") or {})
                results.append({"tool": name, "args": args, "valid": valid, "status": status, "needs_human": nh, "ui_action": ui,
                                "sources": nsrc, "tool_ms": lat, "roundtrip_ms": round(wall, 1), "cost_usd": cost})
                print(f"{'OK ' if valid else 'BAD'} {name:22s} {status:12s} {wall:7.1f} ms  src={nsrc}  {ans[:90]}")
            missing = sorted(set(names) - {c[0] for c in CALLS})
    leaked = [r["tool"] for r in results if r.get("ui_action")]
    ok = all(r["valid"] for r in results) and not missing and len(names) == EXPECTED_TOOLS and not leaked
    out = {"transport": "http" if http else "stdio", "tools": names, "all_valid": ok, "results": results}
    (ROOT / "output").mkdir(exist_ok=True)
    (ROOT / "output" / f"mcp_smoke_{out['transport']}.json").write_text(json.dumps(out, indent=2))
    print("ALL VALID" if ok else f"FAILURES (untested tools: {missing}, ui_action leaked: {leaked}, tools: {len(names)})")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--http")
    a = ap.parse_args()
    sys.exit(0 if asyncio.run(run(a.http))["all_valid"] else 1)
