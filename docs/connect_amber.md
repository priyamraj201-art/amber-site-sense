# Connecting Amber to Site Sense (MCP)

Amber Site Sense is an **MCP server** named `amber-site-sense`. Kaya's agent Amber, or any MCP client (Claude Desktop, Claude Code, MCP Inspector), connects to it and gets 12 tools that let it "see" the site.

| Transport | Address | Use it for |
|---|---|---|
| Streamable HTTP | `https://<your-host>/mcp/` (locally `http://localhost:8000/mcp/`) | Kaya's Amber and any remote agent |
| stdio | `python -m app.mcp_server` | Claude Desktop and local testing |

## 1. Kaya's Amber (remote, over HTTPS)

1. **Set a token** on the server, in `.env`:
   ```
   AMBER_MCP_TOKEN=<output of: python -c "import secrets; print(secrets.token_urlsafe(32))">
   AMBER_PUBLIC_URL=https://<your-host>
   ```
   Without a token, `/mcp` refuses every request that doesn't come from this machine.
2. **Put the server behind HTTPS.** Use a reverse proxy (Caddy, nginx) with a real certificate, or a tunnel (Cloudflare Tunnel, ngrok) to a public `https://` URL. Never expose plain `http://` with a token.
3. **Give Kaya the connection details:**
   ```json
   {
     "name": "amber-site-sense",
     "transport": "streamable-http",
     "url": "https://<your-host>/mcp/",
     "headers": { "Authorization": "Bearer <AMBER_MCP_TOKEN>" }
   }
   ```
   Send the token separately from the URL, through a secret manager or other private channel, never in chat or email.
4. **Check it from outside:** `AMBER_MCP_TOKEN=<token> python scripts/mcp_smoke.py --http https://<your-host>/mcp/` should report `24 tools … ALL VALID`.

The server sends Amber **instructions** on connect: how to read the envelope, never to guess, and to confirm before writing. Each tool also carries **safety hints**:

| Tools | Hint | Effect |
|---|---|---|
| expected_arrivals, vehicle_status, find_material, where_does_this_go, delivery_status, list_open_alerts | read-only | Reads only |
| locate | side effect | Blinks a physical shelf light |
| evidence_pack | side effect | Writes a ZIP/PDF bundle |
| verify_equipment | side effect | With a serial: writes it back to the OFCI register, may raise a mismatch alert |
| confirm_vehicle_match, report_damage, post_supervisor_alert | **write** | First call returns a preview; nothing changes until a second call with `confirm=true` |

These are the main ones. All 24 tools, with their hints, appear in the MCP tool list.

## 2. Claude Code (this repository)

`.mcp.json` in the repository root already points at `http://localhost:8000/mcp/`. Start the server, open Claude Code in this folder and approve the `amber-site-sense` server. If `AMBER_MCP_TOKEN` is set in your shell it is sent as the bearer token; locally no token is needed.

## 3. Claude Desktop (stdio)

`%APPDATA%\Claude\claude_desktop_config.json`:
```json
{ "mcpServers": { "amber-site-sense": {
    "command": "E:\\amber-site-sense\\.venv\\Scripts\\python.exe",
    "args": ["-m", "app.mcp_server"],
    "cwd": "E:\\amber-site-sense" } } }
```
stdio runs locally and needs no token. It uses the same database as the web server (`data/app.db`), or `AMBER_DB` if set.

## 4. Try it

- "What's arriving at Gate 1 in the next hour?" → `expected_arrivals`
- "Has DEL-2211 arrived?" → `vehicle_status`
- "Where are the AHU-3 dampers?" → `find_material`
- "Light up BV2401" → `locate` (the shelf light blinks)
- "Is the CH-2 chiller in the right room?" → `verify_equipment`
- "Report BF1201 as damaged, corner crushed" → `report_damage` returns a preview; after you say yes, Amber calls it again with `confirm=true`

## Limits

- **Photo checks are local only.** `verify_equipment`'s `image_path` is a file path on *this* server, so a remote Amber can't send a photo through MCP. It can pass a typed `serial`, or a person can use the phone page (`/m`).
- **The data is a sample.** It's the synthetic sample project, and the Kaya sources (Last Mile, OFCI) are local mock files. Pointing them at Kaya's real API is the next integration step.
