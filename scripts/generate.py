#!/usr/bin/env python3
"""Build the daily LinkedIn draft from public sources and print it to stdout.

Sources: CISA Known Exploited Vulnerabilities (CVE) + Hacker News (new tech).
If ANTHROPIC_API_KEY is set, Claude writes the post from those facts only;
otherwise a plain template is used. Nothing is posted here: the draft becomes a
GitHub issue that you review (see .github/workflows/daily.yml).
"""
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request

KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
HN_URL = "https://hn.algolia.com/api/v1/search?tags=story&numericFilters=created_at_i>{since},points>60&query={q}"
TOPICS = ["AI", "kubernetes", "devops", "cloud", "open source", "linux", "rust", "programming", "platform engineering", "database"]
STACK = ["nginx", "kubernetes", "linux", "docker", "harbor", "java", "node", "postgres", "openssl", "gitlab", "grafana"]


def get(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {"User-Agent": "linkedin-daily"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def cves(days=3):
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    items = [v for v in get(KEV_URL)["vulnerabilities"] if v["dateAdded"] >= since]
    # stack-relevant first, then the rest
    items.sort(key=lambda v: not any(s in (v["vendorProject"] + v["product"]).lower() for s in STACK))
    return [
        {"id": v["cveID"], "name": v["vulnerabilityName"], "vendor": v["vendorProject"],
         "product": v["product"], "added": v["dateAdded"], "action": v["requiredAction"]}
        for v in items[:3]
    ]


def tech(days=3):
    since = int((dt.datetime.now() - dt.timedelta(days=days)).timestamp())
    seen, out = set(), []
    for q in TOPICS:
        try:
            hits = get(HN_URL.format(since=since, q=urllib.parse.quote(q)))["hits"]
        except Exception:
            continue
        for h in hits:
            if h["objectID"] not in seen and h.get("url") and not any(d in h["url"] for d in ("twitter.com", "x.com")):
                seen.add(h["objectID"])
                out.append({"title": h["title"], "url": h["url"], "points": h["points"]})
    out.sort(key=lambda x: -x["points"])
    return out[:4]


def template(c, t):
    lines = ["New in tech this week", ""]
    for x in t:
        lines.append(f"- {x['title']} {x['url']}")
    if c:
        lines += ["", "Also exploited in the wild (CISA KEV):"] + [f"- {v['id']}: {v['vendor']} {v['product']}" for v in c]
    lines += ["", "Which of these caught your eye?", "", "#Tech #DevOps #Cloud #OpenSource #AI"]
    return "\n".join(lines)


def with_claude(c, t):
    prompt = (
        "Write one LinkedIn post (max 1300 characters, English, plain text, short paragraphs, "
        "max 5 hashtags at the end) for a DevOps/SRE professional about new technologies and developments in IT, from ONLY these facts (ignore empty sections). "
        "Do not invent details, versions or impact. No employer, client or internal names. "
        "End with a question to the reader.\n\n" + json.dumps({"cves": c, "tech_news": t}, indent=1)
    )
    body = json.dumps({"model": "claude-sonnet-5-5", "max_tokens": 900,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    r = get("https://api.anthropic.com/v1/messages", body, {
        "content-type": "application/json", "anthropic-version": "2023-06-01",
        "x-api-key": os.environ["ANTHROPIC_API_KEY"]})
    return r["content"][0]["text"].strip()


if __name__ == "__main__":
    c = cves() if os.environ.get("INCLUDE_CVE") == "1" else []  # CVEs are opt-in
    t = tech()
    if not c and not t:
        sys.exit("no news today")
    try:
        text = with_claude(c, t) if os.environ.get("ANTHROPIC_API_KEY") else template(c, t)
    except Exception as e:  # fall back rather than lose the day's draft
        print(f"claude failed: {e}", file=sys.stderr)
        text = template(c, t)
    print(text)
