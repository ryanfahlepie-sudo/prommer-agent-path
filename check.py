"""Can an AI agent get a buyer to Thomas Prommer?

Walks prommer.net the way a simple AI reader does: read llms.txt, pick the link whose label fits the
request, open it, no JavaScript. A 200 is not a pass. The page must do the job the visitor came for.
Python standard library only. `python check.py` writes docs/, `python check.py --self-test` tests the rules.
"""
import datetime, html, json, re, sys, urllib.error, urllib.request
from pathlib import Path

SITE = "https://prommer.net"
UA = "Mozilla/5.0 (compatible; agent-path-check/1.0)"

# label: which llms.txt link an agent would pick. topic: what the page must be about.
# wrong: what proves it is a different page. form: the visitor must be able to act.
# better: a live page that could take over; it is only suggested if it passes the same rules.
JOURNEYS = [
    dict(id="hire", ask="How do I hire Thomas for AI advisory work?", label=r"advisory", topic=r"advis|consult",
         wrong=r"onboarding", form=True, better=("Advisory", "/en/tech/", "Advisory and interim engagements, with contact form.")),
    dict(id="call", ask="Book me a paid call with Thomas.", label=r"\bbook|\bcall\b|consultation", topic=r"consultation|advisory call",
         wrong=r"onboarding", form=True, better=("Book an expert consultation", "/en/tech/services/expert-consultation/", "Paid advisory call.")),
    dict(id="podcast", ask="Invite Thomas on our podcast.", label=r"speaking|press", topic=r"speak|press|podcast",
         wrong=r"onboarding", form=True, better=("Speaking and podcasts", "/en/press/speaking/", "Topics and speaker request form.")),
    dict(id="who", ask="Who is Thomas Prommer, and is he credible?", label=r"^about", topic=r"background|career|CEO",
         wrong=r"onboarding", form=False, better=None),
]


def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:  # network trouble is not a site bug, keep it apart
        return 0, type(e).__name__


def links(md):
    return [(m[0].strip(), m[1]) for m in re.findall(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", md)]


def judge(status, page, j):
    """Returns (ok, reason). Order matters: the first broken promise is the one the visitor hits."""
    if status == 0:
        return None, f"could not be reached from the checker ({page})"
    if status != 200:
        return False, f"page answers {status}" + (" Gone" if status == 410 else "")
    title = html.unescape(" ".join(re.findall(r"<title[^>]*>(.*?)</title>", page, re.S)[:1])).strip()
    body = re.sub(r"(?s)<(script|style|noscript)[^>]*>.*?</\1>", " ", page)
    words = len(re.sub(r"<[^>]+>", " ", body).split())
    if re.search(r'http-equiv="?refresh', page, re.I) or words < 60:
        return False, f"says 200 OK, but holds only {words} words: a redirect stub that needs a browser"
    if re.search(j["wrong"], title, re.I):
        return False, f'says 200 OK, but it is the wrong page: "{title}"'
    if not re.search(j["topic"], title + " " + " ".join(re.findall(r"(?s)<h1[^>]*>(.*?)</h1>", body)) + " " + body[:60000], re.I):
        return False, "page is about something else"
    if j["form"] and not re.search(r'<form[^>]*method="?post|href="(mailto|tel):', body, re.I):
        return False, "no form or address, so the visitor cannot act"
    return True, f'"{title}"'


def walk(md, fetch):
    out = []
    for j in JOURNEYS:
        hit = next(((l, u) for l, u in links(md) if re.search(j["label"], l, re.I) and u.startswith(SITE)), None)
        ok, why = judge(*fetch(hit[1]), j) if hit else (False, "llms.txt has no link for this")
        out.append(dict(id=j["id"], ask=j["ask"], label=hit and hit[0], url=hit and hit[1], ok=ok, why=why))
    return out


def patch(md, results, fetch):
    """Replace only links that failed, and only with pages that pass the same rules."""
    for j, r in zip(JOURNEYS, results):
        if r["ok"] is not False or not j["better"]:
            continue
        label, path, note = j["better"]
        if not judge(*fetch(SITE + path), j)[0]:
            continue
        line = f"- [{label}]({SITE}{path}): {note}"
        if j["id"] == "podcast":  # keep the newsroom for journalists, but skip the stub in front of it
            line += f"\n- [Press]({SITE}/en/tech/press/): Newsroom, bios and headshots."
        old = next((l for l in md.splitlines() if r["url"] and f"]({r['url']})" in l), None)
        md = md.replace(old, line) if old else md + "\n" + line + "\n"
    return md


def self_test():
    j = JOURNEYS[1]
    pad = "<p>" + "word " * 100 + "</p>"
    good = "<title>Book an Expert Consultation</title>" + pad + '<form action="/x" method="POST">'
    cases = [("good page", (200, good), True), ("gone", (410, ""), False),
             ("stub", (200, '<title>Consultation</title><meta http-equiv="refresh" content="2;url=/x">'), False),
             ("wrong page", (200, good.replace("Book an Expert Consultation", "Book Your Onboarding")), False),
             ("no way to act", (200, good.split("<form")[0]), False), ("network error is not a site bug", (0, "timeout"), None)]
    bad = [n for n, a, want in cases if judge(*a, j)[0] is not want]
    print("self-test:", "FAILED " + ", ".join(bad) if bad else f"{len(cases)}/{len(cases)} ok")
    sys.exit(bool(bad))


def main():
    cache = {}
    fetch = lambda u: cache.setdefault(u, None) or cache.__setitem__(u, get(u)) or cache[u]
    status, md = fetch(SITE + "/llms.txt")
    if status != 200:
        sys.exit(f"llms.txt answers {status}, nothing to check")
    now = walk(md, fetch)
    fixed = patch(md, now, fetch)
    after = walk(fixed, fetch)
    alllinks = [(l, u, fetch(u)[0]) for l, u in links(md)]
    data = dict(checked=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), now=now, after=after,
                links=[dict(label=l, url=u, status=s) for l, u, s in alllinks], patched=fixed)
    d = Path(__file__).with_name("docs"); d.mkdir(exist_ok=True)
    (d / "report.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    (d / "llms-fixed.txt").write_text(fixed, encoding="utf-8")
    tpl = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
    (d / "index.html").write_text(tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")), encoding="utf-8")
    for r, a in zip(now, after):
        print("PASS" if r["ok"] else "FAIL", "->", "PASS" if a["ok"] else "FAIL", "|", r["ask"], "|", r["why"], "| after:", a["url"], a["why"])


if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
