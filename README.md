# Amber Site Sense

**Amber knows where every box, truck and machine on a building site is, notices when one is in the wrong place, and tells the right supervisor with proof.**

*Amber Hackathon · Track 02, contextual intelligence · Team Kleos: Priyam Raj, Konda Abhishekh, Shivam Rawat, Yashwanth*

![The dashboard: gates, alerts, cameras, deliveries, and the Amber chat on the right](docs/img/dashboard.jpg)

## What it catches

Press Play on a camera and these come from the picture itself.

| What went wrong | What Amber reports | Seen by |
|---|---|---|
| **Wrong shelf** | Damper kit `DM0401` is on `L2-B3`. Its delivery challan says `L2-B2`. | Floor 2 store camera |
| **Wrong floor** | Ball valves `BV2401` are at the Level 3 hoist. They belong on Level 2. | Hoist camera |
| **Wrong room** | Chiller `CH-2` is in the Level 3 plant room. It goes in Level 4. Stop the install. | Plant room camera |
| **Wrong gate** | Truck `KY02CD5678` is at Gate 1. It is booked for Gate 2. | Gate camera |
| **Short delivery** | `DEL-2211` should have 6 boxes. 5 were counted. `DM0402` is missing. | Receiver camera |

## The detection is real

![The store camera reads DM0401, sees it stop on the wrong shelf and turns the box red](docs/img/detection.gif)

This is the store camera in the running app, not an edited video. The worker puts the box down, Amber reads its QR code and the shelf beside it, checks the record, and the box turns red.

- **The videos are samples. The results are not.** No list says what a camera should find. Codes, shelf names and number plates are read from the pixels every time.
- **Use your own video.** In a camera tile's source list, choose a webcam, any clip, an RTSP camera or a phone camera app. The same code runs on all of them.
- **It can say "I don't know".** An unclear read goes to a person instead of becoming a guess.

## The problem

A box is missing on site. Someone calls the gate, the store and the hoist, then walks three floors. The answer was on a camera, on a paper challan and in somebody's memory, but never in one place.

Amber joins them: **what the camera saw + what the records say = what is wrong, where, and who should fix it.**

---

## Features

### 1. CCTV that understands

| Level 3 hoist: wrong floor | Level 3 plant room: wrong room |
|---|---|
| ![BV2401 marked red at the Level 3 hoist](docs/img/hoist.jpg) | ![Chiller CH-2 tag read in the Level 3 plant room](docs/img/plant-room.jpg) |

1. **Look.** Each camera checks 5 pictures a second.
2. **Read.** It reads the box QR code and the nearest shelf marker or printed shelf name. Gate cameras read the number plate and the gate pass.
3. **Be sure.** A code must be read twice. A box must stay still for 3 seconds before its shelf is judged, so a box being carried past does not raise a shelf alert.
4. **Check.** The box is compared with the delivery records.
5. **Tell.** If it is wrong, an alert goes to that level's supervisor, with a picture.

### 2. 3D site: click any item

![The 3D building with every item on its rack](docs/img/site-3d.jpg)

Click an item to see **where it was last seen, when, by which camera, and where it should be**. Boxes move in 3D while a camera follows them. The **Cameras** button shows where every camera looks.

![Clicking DM0401 shows last seen, should be, and both challans](docs/img/item-3d.jpg)

**The challan is the proof.** Amber opens the box's own challan and the main delivery challan with the matching line marked, then shows each field as *Same* or *Different*.

![Box challan and main challan side by side](docs/img/challan.jpg)

### 3. Ask Amber, the chat on the right

It is open beside every page. Type or speak a normal question.

| Ask | You get |
|---|---|
| "Where is DM0401?" | Its last place, with **3D**, **Map** and **Challan** buttons |
| "Show the challan for DM0401" | Both challans |
| "Which alerts are open on level 2?" | The open alerts, counted by kind |
| "Has DEL-2230 arrived?" | The gate and delivery status |
| "Open cctv 2" | That camera |

![Amber chat answering about alerts and a challan](docs/img/chat.jpg)

Answers come from the site records, never from the AI's memory. Each shows its confidence, its steps and its sources. Without an AI key, the chat still works on built-in rules.

### 4. Phone: "Where does this go?"

A worker or supervisor opens `/m`, **picks the shelf they are standing at**, and points the camera at the box's QR code. A photo or video works too.

| On the wrong shelf | On the right shelf |
|---|---|
| <img src="docs/img/phone-wrong.jpg" width="330" alt="Not accepted: wrong shelf, with where to move it"> | <img src="docs/img/phone-right.jpg" width="330" alt="Accepted: this is the right shelf"> |

Nothing is saved until they press **Save location**. If that puts the box on its right shelf, the wrong-shelf alert closes by itself.

### 5. Phone: Shared Perception

For places with no CCTV, the phone becomes the camera. The worker does not pick a shelf: **one photo is enough for Amber to work out both the shelf and the box.**

<img src="docs/img/phone-shared.jpg" width="330" alt="One photo: rack L2-B3 and box DM0401 found, and where it should be">

- **Shelf:** from its marker, or from the printed name, such as `L2-B3`.
- **Item:** from the box QR code. For a machine, from its nameplate.
- **Result:** the item, where it is, where it should be, and the alert if it is wrong.

It works on one photo at a time, with the same detection as the CCTV.

### 6. Voice instructions that become notifications

Hold the button and speak: *"Move box BV2401 to shelf L2-B2."*

![The spoken instruction matched to a box, a shelf and a supervisor](docs/img/voice-preview.jpg)

1. **Speech becomes text** in the browser.
2. **The text is matched with the database.** Is there a box `BV2401`? Is there a shelf `L2-B2`? Who looks after that level?
3. **You see it first.** What was heard, which box, which shelf, and who gets it. Nothing is sent until you press **Confirm**.
4. **The supervisor is notified** at once, with a **Done, box moved** button.

![The request is sent and the notification appears](docs/img/voice-sent.jpg)

Any other message works too, such as *"Level 3 hoist is blocked, clear it before 4"*. It goes to the supervisor of the level you name.

### 7. Alerts a supervisor can act on

| All alerts | Supervisor's phone (`/s`) |
|---|---|
| ![Alerts with their buttons](docs/img/alerts.jpg) | <img src="docs/img/supervisor.jpg" width="330" alt="Level 2 supervisor inbox"> |

| Button | What happens |
|---|---|
| **Acknowledge** | "I have seen it." The alert stops escalating. |
| **Done, box moved** | Records the box on its new shelf and closes the request. |
| **Resolve** | Closes it with a note. A misplaced box stays red until it is seen in the right place. |
| **Confirm match / Reject** | For a truck whose plate was not clear enough to decide. |

If nobody responds, the alert goes to the logistics lead (1 minute in the demo, 10 on a real site).

### 8. AI agents working in parallel

```text
amber> investigate DM0401
```

![Five agents search at the same time, then a coordinator writes the answer](docs/img/agents-terminal.jpg)

Amber starts **one agent for each camera, plus one for phone and map scans, all at the same time**. Each looks only at its own records and footage. Then a **coordinator** joins the findings into one timeline and one answer.

| The run above | |
|---|---|
| Agents | 5 in parallel + 1 coordinator |
| Found | `DM0401` on `L2-B3`, which is not its shelf. It belongs on `L2-B2`. |
| Cost | 4,781 tokens, **$0.00237** |

There are three jobs like this: **find a lost box**, **check the stock of all floors**, and **answer a delivery dispute**. The agents can only read. If the coordinator names a box or shelf that is not in the evidence, its text is thrown away and the checked answer is used.

### Also inside

Deliveries log with a timeline for each item · Evidence Pack (ZIP and PDF) for supplier disputes · receiving count and damage report on the phone · equipment nameplate check · 2D map · shelf lights that blink (ESP32, with a simulator).

---

## How it fits together

```mermaid
flowchart LR
    A["CCTV, webcam, RTSP"] --> V["Vision<br/>QR, markers, shelf names, plates"]
    P["Phone photo or scan"] --> V
    V --> R["Rules + confidence"]
    K["Records<br/>orders, deliveries, challans"] --> R
    R --> D[("Site database")]
    R --> N["Alerts to the right supervisor"]
    S["Voice instruction"] --> D
    S --> N
    D --> T["29 Amber tools"]
    T --> C["Amber chat"]
    T --> M["3D site and map"]
    T --> G["Parallel agents"]
    T --> X["MCP: Claude, Kaya's Amber"]
```

## Why you can trust an answer

| Confidence | What Amber does |
|---|---|
| **0.90 or more** | Acts by itself |
| **0.60 to 0.90** | Asks a person to confirm |
| **Below 0.60** | Says "unmatched" and does not guess |

Confidence is calculated, not chosen by an AI. For a box: `reads × steady × clear × place`. One real run of the store camera gave `1.0 × 0.956 × 0.964 × 1.0 = 0.92`. The code is in [`confidence.py`](app/vision/confidence.py).

For number plates: `ocr_mean × (1 − 0.25·distance) × min(1, frames/5) × margin × size`. A gate pass: `(1 − 0.4^reads) × agree`, at most 0.99.

**Messages, move requests, damage reports and truck confirmations asked through Amber show a preview first.** They go ahead only after Confirm.

**Privacy.** Amber does not detect or identify people. CCTV video is not stored. An unknown truck's plate is kept only as a hash, for 24 hours.

---

## Quick start

Needs Python 3.11 or 3.12. No API key needed.

**Windows**

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python scripts\setup.py
.\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**macOS / Linux**

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python scripts/setup.py
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

| Open | For |
|---|---|
| `http://localhost:8000/` | Dashboard, 3D site, Amber chat |
| `http://localhost:8000/s` | Supervisor |
| `http://localhost:8000/m` | Phone |
| `http://localhost:8000/web/demo-qr.html` | QR codes to print and try |

**On a phone:** use the same Wi-Fi and open `https://<laptop-ip>:8443/m`. The app starts this secure address itself, because phone browsers allow the camera only on HTTPS. The first time, tap *Advanced → Proceed*, then *Allow*.

**For AI agents and the AI chat:** copy `.env.example` to `.env` and set `GEMINI_API_KEY`. Without it, the same checks run as plain code and are labelled that way.

### Try it in 3 minutes

| Do this | See this |
|---|---|
| Play **Floor 2 store aisle** | `DM0401` turns red: wrong shelf |
| Play **Hoist landing L3** | `BV2401`: wrong floor. `CH0201`: right floor, no alert |
| Play **L3 plant room** | `CH-2`: wrong room, critical |
| Play **Gate 1**, then **Receiver** | One truck arrives, one is at the wrong gate, one delivery is short |
| Ask Amber "Where is DM0401?" | Its place, 3D and challan |
| **Recording** page: type "move box BV2401 to shelf L2-B2" | Preview, Confirm, notification |
| Phone **Where does this go?** | Accepted or Not accepted |

On a slow laptop, play one or two cameras at a time.

### If something does not work

| Problem | Fix |
|---|---|
| Camera says "no signal" | Press **Play / replay** on the tile |
| Phone camera does not open | Use the `https://…:8443` address, not `http://` |
| Phone cannot reach the laptop | Same Wi-Fi, and allow Python through the firewall |
| Steps say "code worker", not agent | `GEMINI_API_KEY` is missing from `.env`. Add it and restart |
| Start again with fresh data | Restart the server (`AMBER_KEEP_DB=1` keeps the old data) |

---

## For Kaya and developers

**29 tools, 24 of them over MCP.** Any MCP app can connect to `http://localhost:8000/mcp/` (or run `python -m app.mcp_server` for stdio). Requests from outside the laptop need `AMBER_MCP_TOKEN`. Setup: [docs/connect_amber.md](docs/connect_amber.md).

| Group | Tools |
|---|---|
| Deliveries and gates | `expected_arrivals` `vehicle_status` `confirm_vehicle_match` `delivery_status` `evidence_pack` `report_damage` |
| Finding things | `find_material` `find_item` `search_everything` `item_history` `where_does_this_go` `locate` `show_on_map` |
| Alerts and people | `list_open_alerts` `explain_alert` `site_summary` `post_supervisor_alert` `notify_role` `record_instruction` `flag_instruction` `request_move` |
| Cameras and equipment | `open_camera` `play_clip` `camera_control` `filter_view` `verify_equipment` |
| Parallel investigations | `investigate_lost_box` `floor_stock_check` `delivery_dispute` |

Only in the app, not over MCP: `find_item`, `flag_instruction`, `request_move`, `camera_control`, `filter_view`.

Every tool returns the same shape: `status`, `answer`, `data`, `confidence`, `sources`, and what a person should do next.

**From the terminal** (macOS/Linux: `./amber …`, Windows: `.\amber …`)

```text
amber                              chat
amber ask "where is BV2401"
amber investigate DM0401 --cameras 6
amber stock-check --level 2
amber dispute DEL-2211 --claimed 6
amber tools                        all 29 tools
```

**Tests and checks**

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python scripts\eval_amber.py --provider offline
.\.venv\Scripts\python scripts\mcp_smoke.py --http http://localhost:8000/mcp/
```

| Check | Result |
|---|---|
| Automated tests | **409 of 409 pass** |
| 40 site questions, built-in rules, no AI key | Right tool for **40 of 40** |
| Store clip, frame by frame | QR read in 48 of 72 frames, **all 48 correct** |

**Other tools:** `scripts\make_labels.py` prints QR and shelf labels. `firmware\shelf-light\sim.py --device shelf-light-01 --key dev-key-01` simulates a shelf light.

| Job | What does it | Cost |
|---|---|---|
| QR codes and shelf markers | OpenCV, WeChat QR, ArUco | Free, on the laptop |
| Boxes and number plates | YOLO-World, YOLOv9, RapidOCR | Free, on the laptop |
| Nameplates | Gemini or Claude if a key is set, else RapidOCR | Optional |
| Chat | Gemini or Claude if a key is set, else built-in rules | Optional |
| Agents | Gemini 3.5 Flash-Lite, else plain code | $0.00237 for the run above |

```text
app/vision/     camera pipeline: QR, markers, shelf names, plates, confidence
app/rules/      what counts as wrong gate, floor, shelf, room
app/alerts/     who is told, escalation, live push
app/amber/      the 29 tools, chat and parallel agents (packs/)
app/services/   deliveries, challans, 3D building, maps, evidence packs
web/            dashboard, supervisor and phone pages
config/ data/   cameras, site map, sample records and challans
videos/         sample clips
tests/          automated tests
```

Working on the code, or using an AI coding agent on it? Read [AGENTS.md](AGENTS.md) first.

## What is sample, and what is next

- **The site is a sample.** Orders, deliveries and challans are made-up records in Kaya's format. Connecting Kaya's live API is the next step.
- **The clips are samples.** The gate, receiver and plant room clips are animations. In the `*_real.mp4` clips we added clear QR codes and shelf labels to the footage. Amber still has to read them from the picture.
- **Boxes need a readable code.** A box with no label is flagged as unidentified, not guessed.
- **Not yet:** logins for the web pages, and accuracy measured on a real working site.
