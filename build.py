#!/usr/bin/env python3
"""Build the read-only static site from the board.

    python3 build.py

Reads index.html (for design + icons) and data.json (for state), and writes
docs/index.html — a single self-contained page with no editing, no server and
no fetch. GitHub Pages serves whatever lands in docs/.

The site publishes the board in full: vendors, pricing, notes and the fallback
ladder. That's deliberate — see README. Set a flag to False to hold something
back if that ever changes.
"""

import datetime
import json
import os
import re
import sys

# ---- what the public build shows --------------------------------------------
SHOW_VENDOR_NAMES   = True
SHOW_NOTES          = True   # rendered as hover text, same as the local board
SHOW_FALLBACK_PLANS = True
SHOW_VENDOR_TABLE   = True
SHOW_ORDER_BY       = True
SHOW_OWNERS         = True
# -----------------------------------------------------------------------------

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, "docs")


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


def extract(src, pattern, label):
    m = re.search(pattern, src, re.S)
    if not m:
        sys.exit("build failed: could not find %s in index.html" % label)
    return m.group(1)


def snapshot(db):
    """Flatten the live board into what the static page needs."""
    lanes = []
    for lane in db["lanes"]:
        active = lane["activePlan"]
        primary = lane["plans"][0]["id"]
        plan = next((p for p in lane["plans"] if p["id"] == active), lane["plans"][0])
        lead = plan.get("leadTimeDays", lane.get("leadTimeDays"))

        cards = []
        for c in lane["cards"]:
            plans = c.get("plans") or []
            card = {"title": c["title"], "status": c.get("status", "todo"),
                    "na": bool(plans) and active not in plans}
            if SHOW_OWNERS and c.get("owner"):
                card["owner"] = c["owner"]
            if SHOW_VENDOR_NAMES and c.get("vendor"):
                card["vendor"] = c["vendor"]
            if SHOW_NOTES and c.get("note"):
                card["note"] = c["note"]
            if c.get("due"):
                card["due"] = c["due"]
            cards.append(card)

        out = {"id": lane["id"], "name": lane["name"], "subtitle": lane.get("subtitle", ""),
               "cards": cards, "plan": plan["label"]}
        if SHOW_ORDER_BY:
            out["leadTimeDays"] = lead
            out["bufferDays"] = lane.get("bufferDays", 0)
            if lane.get("decideBy"):
                out["decideBy"] = lane["decideBy"]
        if SHOW_FALLBACK_PLANS:
            out["plans"] = [{"label": p["label"], "active": p["id"] == active,
                             "primary": p["id"] == primary,
                             "note": p.get("note", ""),
                             "lead": p.get("leadTimeDays", lane.get("leadTimeDays"))}
                            for p in lane["plans"]]
        lanes.append(out)

    snap = {
        "event": {"date": db["event"]["date"]},
        "generated": datetime.date.today().isoformat(),
        "lanes": lanes,
        "strips": [{"name": s["name"],
                    "cards": [{"title": c["title"], "status": c.get("status", "todo"),
                               "note": c.get("note", "")}
                              for c in s["cards"]]}
                   for s in db.get("strips", [])],
    }
    if SHOW_VENDOR_TABLE:
        snap["vendors"] = db.get("vendors", [])
    return snap


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>55</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Ctext y='.92em' font-size='92'%3E%F0%9F%8D%B7%3C/text%3E%3C/svg%3E">
<style>
__CSS__
/* static build only */
.stamp{margin:26px 2px 0;font-family:ui-monospace,Menlo,monospace;font-size:11px;color:var(--faint)}
.row .rule,.row .t,.plans .pill{cursor:default}
.sec{margin-top:30px}
.sec h3{margin:0 0 11px;font-size:9.5px;letter-spacing:.18em;text-transform:uppercase;color:var(--faint)}
.vend td{padding:9px 12px;font-size:12.5px;color:var(--ink)}
.vend td.num{font-family:ui-monospace,Menlo,monospace;font-size:11.5px}
.vend td.muted{color:var(--muted)}
.vend td.wrap{max-width:280px;white-space:normal;line-height:1.45;color:var(--muted);font-size:11.5px}
</style>
</head>
<body>
<header>
  <div class="brand"><em>55</em> Wine Line 2026</div>
  <div class="cd" id="countdown"></div>
  <div class="spacer"></div>
</header>
<div class="attn" id="attn" hidden></div>
<main>
  <div class="board" id="board"></div>
  <div class="strips" id="strips"></div>
  <div class="sec" id="vendors"></div>
  <div class="stamp" id="stamp"></div>
</main>
<script>
"use strict";
const DB = __DATA__;

__ICONS__

const today = () => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), d.getDate()); };
function parseISO(s){
  const m = s ? /^(\\d{4})-(\\d{2})-(\\d{2})$/.exec(s.trim()) : null;
  return m ? new Date(+m[1], +m[2]-1, +m[3]) : null;
}
const daysBetween = (a,b) => Math.round((b - a) / 86400000);
function addDays(d,n){ const x = new Date(d); x.setDate(x.getDate()+n); return x; }
function fmt(d){ return d ? d.toLocaleDateString(undefined,{month:"short",day:"numeric"}) : "\\u2014"; }
function esc(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[m])); }

function rowOpacity(card, rank){
  if(card.status === "blocked") return 1;
  if(card.status === "done") return .3;
  return Math.max(.34, 1 - rank * .135);
}

function laneStats(lane){
  const ev = parseISO(DB.event.date);
  const live = lane.cards.filter(c => !c.na);
  const done = live.filter(c => c.status === "done").length;
  const dropDead = (ev && lane.leadTimeDays != null)
    ? addDays(ev, -((lane.leadTimeDays|0) + (lane.bufferDays|0))) : null;
  const slack = dropDead ? daysBetween(today(), dropDead) : null;
  const complete = live.length > 0 && done === live.length;
  const next = live.find(c => c.status !== "done") || null;
  let health = "ok";
  if(complete) health = "done";
  else if(slack !== null && slack < 0) health = "late";
  else if(slack !== null && slack <= 7) health = "tight";
  return {live, done, dropDead, slack, complete, next, health};
}

function chainHTML(cards){
  let rank = 0, out = "";
  cards.forEach(c => {
    const op = c.na ? .22 : rowOpacity(c, rank);
    if(!c.na && c.status !== "done") rank++;
    const meta = [];
    if(c.owner) meta.push(esc(c.owner));
    if(c.vendor) meta.push(esc(c.vendor));
    if(c.due){ const d = parseISO(c.due); if(d) meta.push(fmt(d)); }
    out += '<div class="row st-' + c.status + (c.na ? " na" : "") + '" style="opacity:' + op + '"' +
      (c.note ? ' title="' + esc(c.note) + '"' : "") + '>' +
      '<span class="rule"></span><div class="body"><div class="t">' + esc(c.title) + '</div>' +
      (meta.length ? '<div class="meta">' + meta.join(" \\u00b7 ") + '</div>' : "") + '</div></div>';
  });
  return out;
}

function render(){
  const ev = parseISO(DB.event.date);
  const left = ev ? daysBetween(today(), ev) : null;
  const cd = document.getElementById("countdown");
  cd.className = "cd" + (left !== null && left < 0 ? " late" : "");
  cd.innerHTML = "<b>" + left + "</b><span>days out \\u00b7 " +
    ev.toLocaleDateString(undefined,{weekday:"short",month:"long",day:"numeric"}) + "</span>";

  const items = [];
  DB.lanes.forEach(lane => {
    const st = laneStats(lane);
    st.live.forEach(c => { if(c.status === "blocked") items.push(lane.name + " \\u2014 " + c.title); });
    const dd = parseISO(lane.decideBy);
    if(dd && !st.complete && daysBetween(today(), dd) <= 7) items.push(lane.name + " plan call");
    if(st.health === "late" && !st.complete) items.push(lane.name + " past order-by");
  });
  const attn = document.getElementById("attn");
  attn.hidden = !items.length;
  attn.innerHTML = items.length
    ? "<h2>Needs a decision</h2>" + items.map(t => "<button>" + esc(t) + "</button>").join("") : "";

  document.getElementById("board").innerHTML = DB.lanes.map(lane => {
    const st = laneStats(lane);
    const slackCls = st.slack === null ? "" : st.slack < 0 ? " bad" : st.slack <= 7 ? " warn" : "";
    const dd = parseISO(lane.decideBy);
    const decideIn = dd ? daysBetween(today(), dd) : null;

    let nb = "";
    if(st.complete) nb = '<div class="next complete"><div class="lab">Complete</div>' +
      '<div class="ttl">Nothing left in this lane.</div></div>';
    else if(st.next) nb = '<div class="next' + (st.next.status === "blocked" ? " blocked" : "") + '">' +
      '<div class="lab">' + (st.next.status === "blocked" ? "Blocked" : "Next") + '</div>' +
      '<div class="ttl">' + esc(st.next.title) + '</div></div>';

    const plans = (lane.plans || []).map(p =>
      '<span class="pill' + (p.active ? (p.primary ? " on" : " on alt") : "") + '"' +
      ' title="' + esc(p.note) + (p.lead != null ? " \\u2014 \\u2248" + p.lead + " day lead time" : "") + '">' +
      esc(p.label) + '</span>').join("");

    return '<section class="lane' + (st.health === "late" ? " late" : "") + '">' +
      '<div class="lane-head"><div class="lane-headtext"><h2>' + esc(lane.name) + '</h2>' +
        '<div class="lane-sub">' + esc(lane.subtitle) + '</div></div>' + iconSvg(lane.id) + '</div>' +
      '<div class="metaline">' +
        (st.dropDead ? '<span class="pill num' + slackCls + '">order by ' + fmt(st.dropDead) +
          " \\u00b7 " + st.slack + 'd</span>' : "") +
        (dd ? '<span class="pill num' + (decideIn < 0 ? " bad" : decideIn <= 7 ? " warn" : "") +
          '">decide ' + fmt(dd) + '</span>' : "") +
      '</div>' +
      (plans ? '<div class="plans">' + plans + '</div>' : "") + nb +
      '<div class="chain">' + chainHTML(lane.cards) + '</div>' +
      '<div class="lane-foot"><span></span><span class="pill num' + (st.complete ? " good" : "") + '">' +
        st.done + "/" + st.live.length + '</span></div></section>';
  }).join("");

  document.getElementById("strips").innerHTML = (DB.strips || []).map(s => {
    const done = s.cards.filter(c => c.status === "done").length;
    return '<div class="strip"><h3>' + esc(s.name) + ' <b>' + done + "/" + s.cards.length + '</b></h3>' +
      '<div class="chain">' + chainHTML(s.cards) + '</div></div>';
  }).join("");

  const V = DB.vendors || [];
  if(V.length){
    const cols = [["name","Vendor",""],["role","Does what","muted"],["lane","Lane","muted"],
      ["contact","Contact","muted"],["quote","Unit price","num"],["minQty","Min qty","num"],
      ["leadTime","Lead time","num"],["status","Status","muted"],["note","Notes","wrap"]];
    document.getElementById("vendors").innerHTML =
      "<h3>Vendors</h3><div class=\\"vend\\"><table><thead><tr>" +
      cols.map(c => "<th>" + c[1] + "</th>").join("") + "</tr></thead><tbody>" +
      V.map(v => '<tr class="s-' + esc(v.status) + '">' +
        cols.map(([k,, cls]) => '<td class="' + cls + '">' + (esc(v[k]) || "\\u2014") + "</td>").join("") +
        "</tr>").join("") + "</tbody></table></div>";
  }

  const g = parseISO(DB.generated);
  document.getElementById("stamp").textContent =
    "Snapshot \\u00b7 " + (g ? g.toLocaleDateString(undefined,{month:"long",day:"numeric",year:"numeric"}) : DB.generated) +
    " \\u00b7 read-only \\u00b7 the countdown stays live";
}
render();
</script>
</body>
</html>
"""


def main():
    src = read("index.html")
    css = extract(src, r"<style>(.*?)</style>", "the <style> block")
    icons = extract(src, r"@shared-start.*?\*/(.*?)/\*\s*@shared-end", "the @shared icon block")
    snap = snapshot(json.loads(read("data.json")))

    page = (PAGE
            .replace("__CSS__", css.strip())
            .replace("__ICONS__", icons.strip())
            .replace("__DATA__", json.dumps(snap, ensure_ascii=False, indent=1)))

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(page)

    print("wrote docs/index.html  (%.0f KB, self-contained)" % (len(page.encode("utf-8")) / 1024))
    print("  lanes   : %d" % len(snap["lanes"]))
    print("  steps   : %d" % sum(len(l["cards"]) for l in snap["lanes"]))
    print("  vendors : %d" % len(snap.get("vendors", [])))


if __name__ == "__main__":
    main()
