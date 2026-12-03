# Amber Site Sense

Kaya Track 02 (Contextual Intelligence). Amber watches the gates, hoists and stores on a construction site through ordinary cameras, a phone, and cheap shelf lights. It answers the questions site staff ask every day: *has the truck arrived, is it at the right gate, where did that carton go, is this the right chiller.* It answers from Kaya's records, not guesses.

- **Every capability is an MCP tool.** There are 12 tools. Claude Desktop, any MCP host, the dashboard and the phone all use the same tools.
- **Every answer is one JSON envelope**: `status` (ok / needs_human / unmatched / error), `answer`, a **computed** `confidence` with its factors, `sources` (PO line, booking, camera frame and offset, OFCI row), `needs_human` and `human_action`, and `model_info` (models, latency, cost). An `ok` with no sources is rejected by the schema.
- **Nothing is invented.** A code, plate or part that does not match a record comes back as `unmatched` and goes to a person.
- **No people.** The detectors have no person class, and only crops of boxes, plates and labels are stored. Plates and roles are synthetic. An unmatched plate is stored as an HMAC hash only, and that hash is deleted after 24 hours.
- **Kaya data is mocked.** The Last Mile calendar and the OFCI register are JSON files marked `"_MOCK"` in `data/kaya_mock/`. Amber reads them and writes back to them the way it would call Kaya's API.

## Run it (Windows, macOS, Linux; Python 3.11+, tested on 3.12)

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python scripts\setup.py        # fixes OpenCV wheels, downloads QR/ANPR models, seeds, makes labels + synthetic videos
.\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

| URL | What |
|---|---|
| http://localhost:8000/ | Dashboard: live camera tiles (press Play), gates, alerts, cartons, equipment, receive, find, supervisor network, Amber chat |
| http://localhost:8000/s | Supervisor app: inbox for one role, floor feed, post an alert (SSE push, browser notifications, voice) |
| http://localhost:8000/m | Phone and glasses page: "Where does this go?", receive a delivery (live count or POV clip), report damage, verify equipment, Ask Amber by voice. QR codes are decoded **on the phone**. |
| http://localhost:8000/mcp/ | MCP over streamable HTTP |
| `python -m app.mcp_server` | MCP over stdio (Claude Desktop) |

The server re-seeds the sample project on every start, with slot times relative to now. Set `AMBER_KEEP_DB=1` to keep the existing database. Set `AMBER_AUTOPLAY=1` to start the camera replays on boot.

**Phone camera over Wi-Fi** needs HTTPS. Run `python scripts\make_cert.py`, then start uvicorn with `--port 8443 --ssl-keyfile certs/key.pem --ssl-certfile certs/cert.pem` and open `https://<laptop-ip>:8443/m`.

**Connecting Kaya's Amber (or any MCP client):** see [docs/connect_amber.md](docs/connect_amber.md).
- **Remote access:** set `AMBER_MCP_TOKEN` (bearer token) and serve over HTTPS. Without a token, `/mcp` only answers this machine.
- **Agent guidance:** the server gives the agent instructions on how to read results and confirm before writing.
- **Safety hints:** each tool is marked read-only, side effect or write.
- **Claude Code:** `.mcp.json` is included.

**Claude Desktop** (`claude_desktop_config.json`):
```json
{ "mcpServers": { "amber-site-sense": {
    "command": "E:\\amber-site-sense\\.venv\\Scripts\\python.exe",
    "args": ["-m", "app.mcp_server"], "cwd": "E:\\amber-site-sense" } } }
```

**Amber chat** uses offline rules by default, so it needs no API key. Set `ANTHROPIC_API_KEY` (model `ANTHROPIC_MODEL`, default `claude-sonnet-5-5`) or `GEMINI_API_KEY` in `.env`, and `AMBER_PROVIDER=anthropic|gemini`, to use a model. The model only chooses tools and phrases the result. Facts still come from the tool envelopes, and write tools always need a second confirm.

## Demo script (≈5 min)

0. Tiles start paused. Press **▶ Play / replay** on a tile; pressing it again restarts the clip and re-fires its alerts.
1. **Gate 1, Play.** A truck with a misread plate and no pass gets *vehicle needs confirm* (conf 0.83) in the SUP-GATE inbox. The real DEL-2211 truck with its pass then arrives at conf 1.0, Last Mile is updated, and the confirm alert resolves itself. DEL-2190 is at the wrong gate and the alert offers a *Redirect driver* button. An unknown plate raises *unexpected vehicle*, stored as a hash only. DEL-2230 never came: *not arrived*. A crane clash raises *slot conflict*.
2. **Hoist L3, Play.** Ball valve BV2401 rides up to Level 3: *wrong floor*, sent to SUP-L3 and SUP-L2. The chiller part arriving on its own floor raises nothing, and a carton going *out* raises nothing.
3. **Aisle L2, Play.** A damper kit is put on the wrong shelf. That shelf's light blinks red and the right shelf blinks. When the kit is moved to the right shelf the alert resolves itself. An unlabelled box raises *unidentified object*.
4. **Phone `/m` → Receive.** Load `videos/01_gate_pov.mp4`. The browser decodes it and reports *short: expected 6, counted 5, missing DM0402*, with the video offset of each carton. **Evidence pack** gives a ZIP containing a PDF, the crops and the clip.
5. **Verify equipment** with `data/samples/nameplate_wrong.jpg`: *serial CH2-SN-77810 does not match the register (CH2-SN-77801). Hold receipt.* **Room L3 replay** gives *wrong room, stop install* (critical).
6. **Ask Amber** "where are the AHU-3 dampers?" or "light up BV2401", by voice or text. Do the same from Claude Desktop through MCP.
7. Leave an alert unacknowledged for 1 minute and it escalates to LEAD-LOG, then to PM-01.

## Demo clips are hard-coded (scripted mode)

For the demo, each camera in `config/cameras.yaml` has a `script:` next to its `source:` video, for example `videos/04_gate_vehicles.script.json`. In this mode:

- **The video plays as normal**, at its own frame rate, with an on-screen camera name and clock.
- **The vision models are bypassed.** The events listed in the script are sent to Amber's real rules and services at fixed video times: a plate and pass at the gate, a carton crossing the hoist line, a carton resting on a shelf, an unlabelled box, a room check, and a POV count compared against the delivery.
- **The outputs are the same on every play**, because the sample dataset (`data/seed.json`) is fixed.
- **Bounding boxes** come from a script's `tracks`: a fixed `box` for things that do not move, or `keys` for moving ones. Make keys for a new clip with `python -m scripts.track_box <clip> --frame N --box x1 y1 x2 y2` (OpenCV CSRT tracker; `--preview out.mp4` to check it). Boxes are grey until their event fires, then green (ok) or red (alert).
- The older synthetic aisle clip `03_shelf` and its script are still in `videos/` if you want to switch back in `config/cameras.yaml`.
- **Play / replay first resets** whatever that script touches: booking slots are re-timed to now, cartons go back to *expected*, and old alerts are retired. The same alerts therefore fire again on each replay.

| Clip | Script events → fixed outputs |
|---|---|
| `04_gate_vehicles` (Gate 1) | 5.2 s dirty plate, no pass → **needs confirm**. 12.4 s KY01AB1234 + pass → **arrived** (confirm resolves). 19.8 s KY02CD5678 + pass → **wrong gate**. 27.2 s KY99ZZ0000 → **unexpected vehicle** (hash only) |
| `02_wrong_floor` (Hoist L3) | BV2401 in → **wrong floor**. CH0201 in → nothing. BV2402 out → nothing |
| `06_forklift_aisle` (Aisle L2, real-looking forklift clip) | Every box has a bounding box. YS0601 + BF1201 (bay L2-B1), BV2402 (L2-B2), DM0402 (L2-B3) → **stored, correct shelf** (green). Unlabelled stack on L2-B3 → **unidentified object**. DM0401 tracked on the forklift, set down on L2-B1 → **wrong shelf, belongs L2-B2** (red, lights) |
| `05_install_room` (L3 plant room) | CH-2 tag in L3-PR-01 → **wrong room, stop install** (critical) |
| `01_gate_pov` (Receiver POV) | 5 cartons counted → **short delivery**, DM0402 missing |
| `gate2` (Gate 2) | no events |

DEL-2230 *not arrived* and the crane *slot conflict* come from the background jobs, not from a clip.

**To use your own videos:**
1. Copy the clip to `videos/`, either over the existing file or under a new name with `source:` updated.
2. Open its `.script.json` and change each event's `t` (seconds into the clip) to the moment it happens on screen.
3. Optionally add `"box": [x1, y1, x2, y2]`, normalised 0–1. The overlay then draws a box at that spot and saves a crop (plate or carton) as evidence.
4. Restart the server. Remove `script:` from a camera to run the real vision pipeline on its clip instead.

The format is documented at the top of `app/vision/scripted.py`.

## Plain-language names and the Deliveries log

Supervisors see words, not codes. Codes (carton labels, PO numbers, booking ids, zone and camera ids) appear only in an expandable **Details** area.

### Display names

- Gates, shelves, rooms and zones each have a `display_name` column, for example "Gate 1 (North)", "Level 2, Shelf B1" and "Level 3".
  - The values are seeded from `data/seed.json` and `config/zones.yaml`.
  - Older databases get the column added at start-up (`db._add_missing_columns`).
  - When a name is missing, a fallback generator builds one from the id (`L4-C7` → "Level 4, Shelf C7").
- `app/display.py` holds the wording rules:
  - `place()` names any gate, shelf, room, zone, level or camera ("Level 3 hoist").
  - `item()` and `item_name()` turn the PO description into a title, dropping "(sample)", putting the size last and making it plural when there is more than one piece ("Ball valves (2 in)").
  - `qty()` gives counts ("12 pcs").
  - `group_title()` handles a split PO line, for example "AHU-3 damper kit — 1 of 2 boxes".
  - `time12()` gives 12-hour times ("2:52 pm").
- Alerts keep their `message` unchanged.
  - Web routes and SSE also send `display_message` and `display: {headline, line, time, place}`. Example: "Ball valves (2 in) are on the wrong floor." / "Seen at the Level 3 hoist at 5:33 pm. They go to Level 2, Shelf B2."
  - This wording is used in the dashboard toasts, on the Alerts tab and in `/s`, including notifications and speech.
  - MCP tools call `to_dict()` without `display`, so their outputs are byte-for-byte what they were (`scripts/mcp_smoke.py` → ALL VALID).

### Deliveries log

`GET /api/delivery_log?date=today|all&status=&q=` returns one row per delivery and PO line, split by status. Each row carries:
- `title` and `item`;
- `status_word` and `status_level` (crit, warn, ok or info);
- `place` and `time`;
- `clip`: `{camera_id, camera_name, source, offset_s, start_s, end_s, at}`;
- `journey`: booking → gate → hoist → shelf, plus the alerts, in order;
- `details`: the codes;
- `report`: a prefill for the supervisor report form.

Status words:
- **Cartons:** Missing, Wrong floor, Wrong shelf, Stored, Received, Wrong gate, Not arrived, Waiting.
- **Equipment:** Wrong room, Wrong serial, Stored, Received.

Missing boxes and bookings that never arrived get their own rows. The `status` filter takes a word or a level; `q` searches the title, the item and the delivery name.

The **Deliveries** panel sits next to the camera tiles on the Live tab. On screens narrower than 1024 px it has its own tab in the rail. Tapping a row opens a side panel with:
- a clip player that starts 4 s before the event and steps at about 10 fps to 8 s after it, with the event banner over the video and the boxes the tile showed;
- the journey (tap any step that has a recording to play that moment);
- Details;
- **Evidence pack**, **Live camera** and **Report a problem**, which opens `/s` with the zone, type, note and carton filled in.

### Clips (`app/vision/clips.py`)

- `ClipSource.get(camera_id, at_datetime, before_s, after_s)` returns the window around an event.
- `FileClipSource` serves it from the camera's video file, anchored on the event's `offset_s`.
- `NvrClipSource` is a TODO for RTSP cameras: either NVR/VMS playback (ONVIF Profile G) or a rolling event-clip buffer.
- `GET /api/cameras/{id}/clip.jpg?t=` renders one frame with the overlay rebuilt from the worker's past results (`scripted.render_at`).
  - It reads the file with its own reader, so seeking or watching a clip never fires an event, writes a record or resets the scenario (covered by `tests/test_display_log.py`).
- **Privacy rule:**
  - clips exist only around events (alerts, sightings, gate reads), never as continuous recording;
  - limited retention (`retention_days`, default 30; unmatched plates follow the 24 h rule);
  - only supervisor roles may open them, and each open is an audit event. The demo dashboard has no login, so role checks and the audit log are still to be wired up alongside `NvrClipSource`.

## AI assistant (Amber)

Amber answers questions about the site and can drive the app ("open cctv 2", "only level 3 alerts", "show the valves on the map"). Every answer is built from tool results only; nothing is guessed. A name that matches nothing stays unmatched, and a vague one comes back with choices.

### Setup

1. Put a Gemini key in `.env`: `GEMINI_API_KEY=...` (see `.env.example`; never commit `.env`).
2. Optional: `GEMINI_MODEL` (default `gemini-3.5-flash-lite`; `gemini-2.5-flash` is closed to new keys), `AMBER_LLM_TIMEOUT_S` (default 8).
3. Without a key, or if Gemini fails or runs out of time, Amber answers with the offline rules and the card shows **AI offline**. The offline tests and the eval in offline mode need no key.

### How a question is answered (`app/amber/`)

- `POST /api/amber/chat` takes `{text, role, screen: {tab, selected_alert_id, selected_camera}, history_id}`. All three pages (`/`, `/s`, `/m`) send the role and what is on screen, so "my level", "this alert" and "here" work.
- `context.py` builds the context block (role, level, shift, screen) and keeps the last 10 turns per `history_id` for 30 minutes. "And the other one?" right after a choice is turned into the choice not picked yet, before any model sees it.
- `gemini.py` runs Gemini function calling with every tool declared: up to 5 rounds inside an 8 s budget, temperature 0. Token use and cost go in `model_info` (priced at $0.30 in / $2.50 out per 1M tokens).
- Write tools are always called with `confirm=false` from chat. The card shows **Confirm**, which posts `POST /api/amber/confirm`; only the four write tools are allowed there.
- The card shows the answer, a confidence chip, a sources chip, choice buttons, Confirm/Cancel, **▶ Clip**, **🗺 Map** and **📷 Camera** buttons, and who answered (Gemini or offline rules). Hold-to-talk is kept on `/s` and `/m`.

### Tools (22; `app/amber/tools.py`)

| Kind | Tools |
|---|---|
| Original 12 | expected_arrivals, vehicle_status, confirm_vehicle_match (write), find_material, where_does_this_go, locate, delivery_status, report_damage (write), verify_equipment, list_open_alerts, post_supervisor_alert (write), evidence_pack |
| App actions (return `data.ui_action`) | open_camera, play_clip, camera_control, filter_view, show_on_map, notify_role (write) |
| Vague questions | search_everything, site_summary, explain_alert, item_history |

- Camera aliases live in `config/cameras.yaml` (`aliases:`): "cctv 2", "cam 2", "south gate", "hoist cam" and so on. Matching is fuzzy, but numbers must agree and the best match must be clear. "Gate" alone asks which gate.
- MCP gets 20 of them (`camera_control` and `filter_view` only make sense on the dashboard). Read tools carry `readOnlyHint`, and MCP results carry links (stream, frame, clip, map) instead of `ui_action`. Set `AMBER_PUBLIC_URL` to make the links absolute.

### Eval (`tests/eval/amber_questions.jsonl`, `scripts/eval_amber.py`)

40 questions, each with the expected tools and facts that must appear in the answer. The script plays every scripted camera into its own database first, so results do not depend on the demo state.

```powershell
.\.venv\Scripts\python scripts\eval_amber.py --provider offline
```

```powershell
.\.venv\Scripts\python scripts\eval_amber.py --provider gemini --delay 12
```

`--delay` spaces the questions out for the free-tier quota (about 6 requests a minute). Results go to `output/eval_amber_<provider>.json`.

Results on 3 December 2026 (40 questions, this laptop):

| Provider | Tool accuracy | Fact rate | Latency p50 / p95 | Cost | Fell back to offline |
|---|---|---|---|---|---|
| Gemini (`gemini-3.5-flash-lite`) | **95%** (38/40; target 85%) | 76% | 4.6 s / 8.0 s | $0.0017 per question ($0.070 for 40; 218k tokens in, 1.6k out) | 6 of 40 (8 s timeout) |
| Offline rules | 100% | 100% | 3 ms / 53 ms | $0 | n/a |

How to read the Gemini row:
- The **fact rate** checks for exact words in the answer, so it counts rewording as a miss. For example, "Opening CCTV 2" is marked wrong because the expected words were "gate 2", and "short one damper kit" is marked wrong because the expected word was "missing". Six misses are rewording of this kind.
- Two misses were real wrong answers, and both are fixed in the tools:
  - "What's on shelf B3?": `find_material` now answers with the shelf's contents.
  - "Where is the chiller on the map?": `find_material` now finds equipment by name.
  - In a re-run of those two questions, both were correct (one from Gemini, one from the offline fallback after a timeout). The table above still shows the full run before these fixes.
- The two tool misses: "what happened to the ball valves" went to `search_everything` instead of `item_history`, and the chiller question went to `find_material` instead of `show_on_map`.
- About 6.2k input tokens per call are the 22 tool declarations and the system prompt.

## Find it map

`config/site_map.yaml` draws Gates and laydown, Level 2 and Level 3 on one shared view, lists every place (gates, hoist landings, shelves, rooms, cameras, waypoints), and joins them in a graph for routing. Hoist rides are graph edges between levels. Levels 1 and 4 are not drawn yet; items going there show their destination in words.

- `GET /api/map?level=` returns, for each item, where it was last seen, where it should be, a colour, the time and source, a confidence, and an honest accuracy:
  - a **sharp pin** when a camera saw it resting on a shelf;
  - a **shaded circle** when it was only seen near a place (hoist landing, gate, receiving, the store). Items never seen on a floor are listed under the map, not pinned.
- Level tabs show how many items are misplaced on each level.
- Tapping a pin shows the item, where it goes, when it was last seen and by which camera, and how sure we are. The buttons:
  - **▶ Clip** plays the recorded moment;
  - **Navigate** draws the route line and lists plain steps (`GET /api/map/route`);
  - **Route to where it goes**;
  - **Light up shelf** (the `locate` tool);
  - **Found / moved it** records a sighting on the chosen shelf and runs the normal shelf rules, so a wrong-shelf alert resolves;
  - **Not here** lowers the location confidence and logs an info note for the level supervisor.
- "You are here" is the hoist landing of the chosen level (Gate 1 on the ground), or the shelf or room label you scan or type (`KYS1:L2-B3`, `KYR1:L3-PR-01`; `GET /api/map/where`).
- Amber's `show_on_map` opens the map at the item's pins, and its map cards have a 🗺 button. On the phone, `/m` has a **Find it** mode that scans labels for "you are here".

## 3D site (dummy BIM)

The **3D site** tab (cube icon) shows the building in a green and white BIM style, drawn with three.js loaded from a CDN, so it needs internet. There is no real BIM file yet: `app/services/bim.py` generates a stand-in model from the seed.

**The generated building:**
- Shape: an L-shaped block with a wing and a stair bump, five floors and a hoist mast.
- Ground floor: a yard with Gate 1 and Gate 2, a site road, laydown, receiving and a crane pad.
- Upper floors: on each floor, the stores, plant rooms, electrical room, riser, offices and shell areas are packed along a corridor with different sizes.
- Racks: they vary in length, height and aisle width. The seed shelves (Level 2 B1–B3, Level 3 A1–A2) sit next to filler racks C1, C2 and so on.
- Stability: a fixed random seed means the building is the same on every load.
- Real model later: to use a real IFC/BIM model, replace `model()` with a loader that returns the same shape.

**Anchors and routes:** every "Find it" map place has a 3D anchor. Routes reuse the map's `sitemap.route()`, so the 3D directions match the 2D map's steps word for word.

**Ways in:**
- **Click a CCTV picture** on the Live tab. The view flies to the room or area that camera covers and cuts away the floors above. It highlights the camera's view cone and shows the live feed in the corner (still preview only, never stored).
- **Ask Amber where something is**, for example "where are the AHU-3 dampers?". The answer's box codes come from the tool results (`find_material`, `show_on_map`), never from the model's wording. The view then works like a map app:
  1. zooms out, flies in and drops a pin (coloured by status) on the box's rack slot;
  2. pins the other matching boxes;
  3. draws the walking route from Gate 1 with a moving dot and "You are here";
  4. lists the steps. You can change the starting point to Gate 2, Receiving or the hoist.

  Amber's chat card also gets a 🧊 3D button.
- **Use the tab directly:** level buttons (All, Ground, L1–L4, with the floors above cut away), a "Where is…" search box, and a list of items. Tapping a box or a camera icon in 3D works too.

**API:**
- `GET /api/bim` returns the model and items.
- `GET /api/bim/items` returns item markers: last seen position, where each item should be, status, accuracy, and the clip.
- `GET /api/bim/route?to=<item or place>&src=GATE-1` returns 3D points plus steps.
- `GET /api/bim/focus?camera=<id>` returns what a camera covers.

Items seen only at a hoist or gate get a shaded circle instead of a sharp position, the same rule as the 2D map.

## Architecture

```
cameras (RTSP / mp4) ──► CameraWorker (newest frame, 5 fps) ──► pipeline per camera kind
   gate:  pass QR (WeChat CNN) + ANPR (fast-alpr ONNX → RapidOCR rec) → vote over 1.5 s → rules/vehicles
   hoist / floor entrance: QR tracks + line crossing → direction → rules/cartons (wrong_floor)
   aisle: box detector + IoU tracker → crop QR → ArUco shelf marker → resting → rules/cartons (shelf, put-away, lights)
   room:  ArUco room marker + equipment tag → services/equipment.room_check
phone / glasses ─ codes decoded on device ─► /api/scan, /pod, /damage, /equipment/verify
rules ─► alerts (dedup/merge, routing by zone → on-shift supervisor or backup, escalation chain, SSE) ─► /s inbox, toasts
       ─► devices (shelf-light command queue, long-poll, per-device key) ─► ESP32-C3 / sim.py
all services ─► 22 Amber tools (app/amber/tools.py) ─► FastMCP (20 tools, stdio + /mcp) and Amber chat (Gemini / offline)
SQLite (WAL) · synthetic seed · Kaya mocks (Last Mile, OFCI) with write-back
```

Confidence is computed, never asserted:
- **Plate only:** `ocr_mean × (1 − 0.25·distance) × min(1, frames/5) × margin_factor × size_factor`. Look-alike characters such as O/0 and B/8 cost 0.3. A match must be unique by a margin of 1.0 or more.
- **Gate pass QR:** 0.97 on its own, or 1.0 if the plate agrees.
- **Carton location:** read quality, from aisle-resting plus two reads (1.0) down to a hoist pass.
- **Thresholds:** ≥ 0.90 auto, 0.60–0.90 asks a human, < 0.60 unmatched (`config/settings.yaml`).

## Tests and measurements (this laptop: Windows 11, CPU only)

`python -m pytest -q` gives **125 passed** (no API key needed). Phase 3 and 4 tests are in `tests/test_amber_phase3.py` (aliases, roles, times, every `ui_action`, the two-step notify, context, choices, Gemini loop with a fake client, fallback, MCP output, the offline eval) and `tests/test_map.py` (pins, accuracy, routes and steps, Not here, Found, Light up). The earlier tests cover:
- Envelope rules and the confidence thresholds.
- Plate normalisation, look-alike distance, ties and hashing.
- Every vehicle outcome: arrived, wrong gate, early, needs confirm → confirm, unexpected (hash only, deleted at 24 h), not arrived, cannot determine (camera down), left without unloading, duplicate merge, slot conflict.
- Carton rules: wrong floor inbound, outbound never alerts, unknown direction needs 2 sightings 30 s apart, dedup, wrong shelf → lights → put-away auto-resolve, unknown code → unmatched.
- Routing and escalation with a fake clock, including acked alerts not escalating and info alerts going to the digest.
- Device keys and the command queue.
- Find thresholds and offline Amber intents.
- Label round trips: image → QR/ArUco, and PDF → PyMuPDF raster → QR.
- Crops are never full frames.

`python scripts/mcp_smoke.py` (stdio) and `--http http://localhost:8000/mcp/` both report **20/20 tools, every envelope valid** (ALL VALID), and check that no `ui_action` leaks to MCP.

### Pipeline throughput (`scripts/run_on_video.py`, one camera, as fast as possible)

| Video | Camera | ms/frame mean (p95) | Capacity fps | QR read rate* | Result |
|---|---|---|---|---|---|
| 01_gate_pov | phone POV | 12.0 (22.9) | 83 | 0.57 | 5 of 6 cartons → short_delivery, DM0402 missing ✔ |
| 02_wrong_floor | hoist L3 | 7.4 (14.9) | 135 | 0.56 | 1 wrong_floor (BV2401). None for the outbound or right-floor carton ✔ |
| 03_shelf | aisle L2 | 16.8 (28.6) | 60 | 0.11 | wrong_shelf → put-away auto-resolved, plus 1 unidentified_object ✔ |
| 04_gate_vehicles | gate 1 | 35.5 (55.7) | 28 | 0.31 (pass QR) | 4 vehicles: 2 matched, 1 needs_human (misread, conf 0.83), 1 unmatched. Plus wrong gate, not arrived, slot conflict ✔ |
| 04 with CAM-GATE-2 disabled | gate 1 | 34.7 | 29 | 0.31 | DEL-2230 → *cannot determine* instead of *not arrived* ✔ |
| 05_install_room | room L3 | 11.6 (13.7) | 86 | 1.00 | wrong_room (critical, PM copied) ✔ |

\*Fraction of processed frames with at least one decoded QR, over the whole clip. Many frames have no label in view, so this measures coverage, not decoder accuracy. Every carton that should be read was read.

**Live server, 5 cameras at once:** each camera holds the configured **5.0 fps**, at 6–32 ms per frame (gate ≈ 22–32 ms, aisle ≈ 13 ms, hoist ≈ 6 ms, room ≈ 10 ms). That totals about 0.4 CPU-core. One laptop core should handle roughly 10 cameras at 5 fps.

### Latency and cost per MCP tool

| Tool | Latency (stdio / HTTP, tool time) | Cost |
|---|---|---|
| expected_arrivals | 3–5 / 7–8 ms | $0 (rules + SQLite) |
| vehicle_status | 4–5 / 7–9 ms | $0 |
| confirm_vehicle_match | 4 / 5 ms | $0 |
| find_material | 5–6 / 7–8 ms | $0 |
| where_does_this_go | 4 / 7 ms | $0 |
| locate (blinks a shelf light) | 5 / 10 ms | $0 |
| delivery_status | 7 / 11 ms | $0 |
| report_damage | 4 / 7 ms | $0 |
| verify_equipment, record lookup or typed serial | 3–12 / 7–9 ms | $0 |
| verify_equipment, nameplate photo, local OCR | ≈ 0.8 s | $0 (RapidOCR ONNX) |
| verify_equipment, nameplate photo, VLM | 1–3 s *(estimate)* | ≈ $0.002 Sonnet 5.5 / ≈ $0.0005 Gemini Flash *(estimate, ~1k image tokens)* |
| list_open_alerts | 4–6 ms | $0 |
| post_supervisor_alert | 5–7 ms | $0 |
| evidence_pack (ZIP + PDF) | 9–17 ms | $0 |

**Amber chat:**
- **Offline rules:** about 5–10 ms, $0.
- **With an LLM:** about 2 model calls per question, roughly 2k input and 200 output tokens (tool schemas plus system prompt come to about 460 tokens). That is about **$0.006 per question on Claude Sonnet 5.5** ($2/$10 per million tokens) or about **$0.001 on Gemini 2.5 Flash**, with 1–3 s latency. These are **estimates**: no API key was configured on the build machine, so they were not measured.
- **Running cost of the vision pipeline:** $0. Everything runs locally on CPU, with no cloud calls per frame.

**Hardware per site (indicative):**
- Existing IP cameras, or about $40 each.
- One mini PC or laptop.
- About $8 per ESP32-C3 shelf light.
- Phones the crew already carry.

## Privacy and safety

- No person class exists in any detector path. If an optional model has one (YOLO-World, COCO), it is filtered out (`BANNED`).
- Only crops of plates, boxes, labels and nameplates are stored. `save_crop` refuses any crop larger than 60% of the frame, and a test enforces this.
- The phone sends only decoded codes. A POV clip is uploaded only as proof for a receipt and is never analysed on the server.
- Plates that do not match a booking are stored as an HMAC (`SITE_SECRET`) and deleted after 24 h. They never appear in alert text.
- Roles are synthetic (SUP-L2, RCV-01 …), and there are no names or phone numbers. Demo login is by role.
- Write actions (report damage, post an alert, confirm a vehicle) need a second explicit `confirm=true` call. Amber chat never confirms on its own.
- Shelf lights authenticate with a per-device key, stored as a hash in the database.

## Repository map

`app/`: `envelope.py` · `models.py` · `seed.py` · `plates.py` · `rules/` (vehicles, cartons) · `alerts/` (routing, service, sse) · `services/` (find, deliveries, equipment, evidence, lastmile, supervisors, vehicles) · `vision/` (qr, markers, anpr, detector, pipeline, worker, nameplate) · `amber/` (tools, offline, anthropic, gemini) · `mcp_server.py` · `routers/` · `main.py`
`web/`: dashboard, `/s`, `/m` · `scripts/`: setup, make_synthetic_video, make_labels, run_on_video, mcp_smoke, make_cert · `firmware/shelf-light/`: ESP32-C3 PlatformIO and `sim.py` · `tests/` · `config/` · `data/` (seed, Kaya mocks, samples) · `docs/pitch_outline.md`

Gate camera footage: `videos/04_gate_vehicles.mp4` (Gate 1) and `videos/gate2.mp4` (Gate 2) are now real-looking truck clips (Gate 1 repeats a 3.9 s arrival so the four scripted vehicle events at 5.2–27.2 s still fire). Their scripts set `osd_mask` to cover the label burned into each clip. The plates in the picture are not the scripted KY plates. The earlier synthetic versions are in `videos/_old/`. Note that `make_synthetic_video` would overwrite these files.

Useful commands:
- `python scripts/run_on_video.py --video videos/04_gate_vehicles.mp4 --camera CAM-GATE-1` replays a clip offline with a frozen clock. Add `--disable CAM-GATE-2` to simulate a camera that is down.
- `python scripts/make_labels.py` writes printable PDFs to `output/labels/`: 4x6 carton labels, A4 2-up carton labels, gate passes, equipment tags, and 100 mm ArUco markers with a 20 mm quiet zone.
- `python firmware/shelf-light/sim.py --device shelf-light-01 --key dev-key-01` runs a shelf light without hardware.

## Deviations from the spec, and known limits

- **Demo clips run in scripted mode** (see above): on-screen outputs are hard-coded per clip and fed through the real rules. The live vision pipeline is still in the code and is what the throughput table measures; remove `script:` from a camera to use it.
- **Python 3.12**, not 3.11. Python 3.11 was not installed on the build machine. Nothing in the code depends on 3.12.
- **The Torch DLL is blocked by Windows Application Control** on the build machine, so YOLO-World and EasyOCR cannot load. The code supports both (`requirements-torch.txt`, `detector: yoloworld` in settings) and falls back automatically:
  - The box detector becomes a **classic HSV kraft-colour plus contour detector**, with convex-hull fill and an IoU tracker. QR "pseudo-boxes" cover labelled boxes the colour detector misses.
  - Plate OCR becomes **RapidOCR (ONNX) in recognition-only mode** on the plate crop.
  - The classic detector suits the synthetic videos. On real footage, enable YOLO-World on a machine that allows Torch.
- **fast-alpr's plate detector seldom fires on the synthetic plates**, so a contour plate-finder fallback (nested-box suppression) handles most of them. Plate confidence includes a **plate-height factor** (min(1, h/50 px)) so that tiny, blurry reads cannot auto-confirm.
- **`mcp<2`** is pinned, because mcp 2.x imports pywin32, which is also blocked on this machine.
- **Escalation covers warning and critical alerts**, not only critical, so that the demo's wrong_floor alert escalates. Info alerts go to a digest.
- **Seeded synthetic camera uptime** (2 h of history for the gate cameras) is what lets *not arrived* and *cannot determine* be told apart right after a fresh seed.
- **Ordering in 04_gate_vehicles:** the misread no-pass truck comes first, so its needs-confirm is later resolved by the real truck's pass.
- **Merged files:** API routers live in two files (`core.py`, `network.py`) rather than one file per area.
- **Gate direction:** gate cameras treat every vehicle as inbound (`in`). Exit handling (*left without unloading*, dwell time) is implemented and tested, but the synthetic gate video has no exits.
- **QR read rate on 03_shelf is low (0.11).** Labels on resting boxes are small and seen at an angle. Shelf state still resolves correctly, because two agreeing reads are enough.
- **LLM paths** (Claude, Gemini, VLM nameplate reading) are implemented but **were not exercised live**, because no API keys were present. The offline rules provider and RapidOCR nameplate reading were used and tested.
- **Real RTSP cameras, the real ESP32 hardware and phone HTTPS over Wi-Fi were not tested here.** The simulator, the mp4 replays and localhost were used instead.
