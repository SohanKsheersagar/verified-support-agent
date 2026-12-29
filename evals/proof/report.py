"""Keep synthetic evidence browsable offline after the temporary server is gone."""

import hashlib
import json
from html import escape

STYLE = """
body{margin: 3rem auto;max-width:58rem;padding:0 1rem 3rem;background:#f5f6f3;color:#162f2c;
font:17px/1.5 system-ui}h1,h2,p{margin:.35rem 0}h2{font-size:1.15rem}
section,article{background:white;border:1px solid #d6ded6;border-radius:12px;padding:1rem 1.3rem;margin:1rem 0}
small,a,summary{color:#116453}summary{cursor:pointer}summary,small{font-weight:600}
aside{background:#eef4ee;border-radius:8px;padding:.75rem;margin-top:1rem}
pre{white-space:pre-wrap;overflow-wrap:anywhere}audio,img{width:100%}audio{margin-top:1rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:1rem}
"""


def card(index, turn):
    answer = turn.get("reply") or turn.get("ticket_id") or "No result"
    state = turn.get("state", "incomplete")
    result = " · ".join(filter(None, [state, turn.get("source"), turn.get("rating")]))
    title = turn["channel"].upper()
    if "start_ms" in turn:
        title += f' · {turn["start_ms"]/1000:.1f}s'
    body = f"""<article><small>{index:02} · {title} · {escape(result)}</small>
        <h2>{escape(turn["ask"])}</h2><p>{escape(answer)}</p>"""
    if heard := turn.get("playback"):
        body += f"""<aside><strong>Whisper replay</strong>
        <p>Caller · {escape(heard.get('caller','—'))}</p>
        <p>Agent · {escape(heard.get('agent','—'))}</p></aside>"""
    details = escape(json.dumps(turn, indent=2, ensure_ascii=False))
    return (
        body
        + f"<details><summary>Expected facts and recorded decision</summary><pre>{details}</pre></details></article>"
    )


def write_report(folder, report):
    (folder / "run.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    status = "Passed" if report["passed"] else "Failed"
    page = [f"""<!doctype html><html lang="en"><meta charset="utf-8">
        <meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Trailhead · {status}</title><style>{STYLE}</style>
        <main><small>TRAILHEAD OUTFITTERS / SYNTHETIC VERIFICATION</small>
        <h1>{status} · {report["mode"]}</h1>
        <p>{report["started"]} · Checkout {escape(report["revision"])} · <a href="run.json">Evidence JSON</a>
        · <a href="SHA256SUMS">Checksums</a></p>"""]
    if "error" in report:
        page.append(f'<p>{escape(report["error"])}</p>')
    if (folder / "call.wav").exists():
        page.append("""<section><h2>Simulated browser call</h2>
            <p>Caller on the left, Kokoro on the right. Both channels captured in Chrome.</p>
            <audio controls preload="metadata" src="call.wav"></audio>
            <a href="call.wav" download>Download WAV</a></section>""")
    page.extend(card(i, t) for i, t in enumerate(report["turns"], 1))
    if report["screens"]:
        page.append('<h2>Browser evidence</h2><div class="grid">')
        for shot in report["screens"]:
            page.append(f'<a href="{shot}"><img loading="lazy" alt="{shot}" src="{shot}">{shot}</a>')
        page.append("</div>")
    page.append("</main></html>")
    (folder / "index.html").write_text("\n".join(page))
    with (folder / "SHA256SUMS").open("w") as sums:
        for path in sorted(folder.iterdir()):
            if path.name != "SHA256SUMS":
                print(hashlib.sha256(path.read_bytes()).hexdigest(), " " + path.name, file=sums)
