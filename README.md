# Wine Line 55 — Command Center

Lightweight board for the 2026 Muni bar crawl across Ruby Wine, Horsie's and
Bar Part Time. No dependencies, no framework, no build step.

Two halves:

- **The board** (`index.html` + `server.py` + `data.json`) — editable, runs locally.
- **The site** (`docs/index.html`) — a read-only snapshot published to GitHub Pages.
  Built by `build.py`. Nothing is withheld; the site shows the board in full,
  vendors and pricing included. That's a deliberate call — the URL is unguessable
  enough for the purpose and nothing here is worth hiding.

## Publish an update

```
python3 build.py && git add -A && git commit -m "board update" && git push
```

Pages picks it up in a minute or so. Editing only ever happens locally — the
published page has no controls and writes nothing.

## Run the editable board

```
cd "Wine Line Command Center" && python3 server.py
```

Opens `http://localhost:8791/` and saves every edit to `data.json` in this folder.
(8787 is taken by Life Org; if 8791 is busy too it walks up to the next free port
and prints the URL.) A snapshot of the previous state lands in `backups/` once a day.

Opening `index.html` directly (file://) will not save to disk — use the server.

## How it reads

- **Lanes are deliverables**, not statuses. Cards run top to bottom in chain order.
- **Order by** = event date − (lead time + buffer). That's the drop-dead date to place
  the order. The number in parentheses is days of slack. Lane's top edge goes
  green → amber (≤7d) → red (past).
- **Plan A / B / C** in each lane header is the fallback ladder. Switching greys out
  the steps that don't apply to the active plan instead of deleting them.
  **Decide by** is the date you have to make that call.
- **Needs a decision** strip at the top collects everything blocked, every plan
  decision coming due, and every lane past its order-by date.
- **Ops and Comms** are the chip rows at the bottom — click to cycle status.
- Each lane shows a **Next** box: the first step that isn't done. Steps behind it
  fade out, so a lane reads at a glance. Click a step's left rule to cycle its
  status (todo → doing → done → blocked); click the text to open the editor.
- Accent is Muni red `#cf2645`, taken from the fill in the Muni worm logo SVG.
  A lane's plan pill turns red when it's on a fallback rather than the primary plan.

Lead times and buffers per lane live in `data.json` (`leadTimeDays`, `bufferDays`) —
update them as real quotes come in and every order-by date recalculates.
