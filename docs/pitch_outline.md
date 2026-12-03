# Amber Site Sense: pitch outline (3 min + demo)

1. **The problem (20 s).** On a busy site, nobody knows whether the 2 pm truck came, which gate it is at, or where the valves went after the hoist. The answer is buried in delivery notes, WhatsApp threads and somebody's memory, and every miss costs crane time, re-orders and rework.
2. **What Amber is (20 s).** Contextual intelligence layered on Kaya. It reads cameras, phones and cheap shelf lights, matches what it sees against Kaya records (POs, the Last Mile calendar, the OFCI register), and tells the right supervisor what is wrong, where it is wrong, and what to do.
3. **Why trust it (30 s).**
   - Every answer comes with its sources (PO line, booking, camera frame and offset) and a confidence that is computed, not asserted.
   - Below 0.9 it asks a person. If nothing matches, it says *unmatched* and does not guess.
   - Everything is an MCP tool, so Claude, the dashboard and the phone all use the same checked logic.
4. **Live demo (2 min).** Gate (arrival at conf 1.0, misread → confirm, wrong gate, not arrived vs camera down), hoist (wrong floor, the outbound carton raises nothing), shelf lights, phone receive (short by one, with video offsets), chiller serial mismatch, then Ask Amber by voice.
5. **Privacy (15 s).** No person detection. Crops only. Unmatched plates are hashed and deleted after 24 h. Roles are synthetic. The phone decodes on the device.
6. **Cost (15 s).**
   - Vision runs locally on CPU: 5 cameras at 5 fps on about 0.4 of a laptop core, for $0 a month.
   - Tools respond in under 20 ms.
   - The LLM is optional, at about $0.006 a question on Sonnet 5.5 or $0.001 on Gemini Flash (estimated).
   - Hardware: existing cameras plus about $8 per shelf light.
7. **Next (10 s).**
   - Kaya API instead of the mocks.
   - YOLO-World on real footage.
   - RTSP cameras on site.
   - Glasses POV for receiving.
   - Pilot on one floor for two weeks, measuring searches avoided and re-orders prevented.
