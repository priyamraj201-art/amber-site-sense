# Rules for anyone changing this code (people and AI agents)

Amber Site Sense tells a site team what is in the wrong place. People act on it, so every result must be real.

## Detection and answers

1. **Results come from the picture.** Boxes, shelves, rooms and plates are read by `app/vision/` from the frames. Never add a file, list or timer that says what a camera will find.
2. **No special cases for demo items.** Do not write code that checks for `DM0401`, a clip's file name or a time in a video. Where something belongs comes from the records (`data/`, the database).
3. **A new clip goes through the same pipeline.** If it is not read, improve the clip or the vision code. Do not fill in the answer.
4. **Do not invent.** Unclear means `needs_human`. No match means `unmatched`. An empty answer is better than a wrong one.
5. **Confidence is calculated** in `app/vision/confidence.py` and the vehicle rules. Never type a number in to make a result look good.
6. **An AI model may choose tools and word an answer.** Places, counts and codes come only from tool results.

## Actions

7. **Messages and changes people ask Amber for need a preview, then Confirm.** Agents in `app/amber/packs/` are read-only.
8. **Say which is which.** Code fallbacks are labelled "code worker". Sample data is called sample data.

## Privacy and secrets

9. No person detection or identification. Do not store CCTV video. Unknown plates only as a hash, for 24 hours.
10. Keys live in `.env` only. Never commit keys or real challans.

## Before you finish

- Run `python -m pytest -q`. Tests need no API key. A few use a stand-in for Gemini so they run offline; that is only for tests.
- Running the app or tests changes files in `data/` and `output/`. Do not commit those changes.
- If you change the tools, update the counts in `README.md` (29 in the app, 24 over MCP) and `docs/connect_amber.md`.
- If you replace a sample clip, play it in the app and check that its codes are read (`tests/test_real_cctv.py`).

## Where things are

| Change | File |
|---|---|
| What a camera reads | `app/vision/` |
| What counts as wrong | `app/rules/` |
| Who gets an alert | `app/alerts/`, `config/zones.yaml` |
| Tools, chat | `app/amber/tools.py`, `app/amber/` |
| Parallel agents | `app/amber/packs/` |
| Cameras and clips | `config/cameras.yaml` |
| Speeds and limits | `config/settings.yaml` |
