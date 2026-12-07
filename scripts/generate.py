#!/usr/bin/env python3
"""Build the daily LinkedIn draft from public sources and print it to stdout.

Sources: CNCF, Grafana, Kubernetes, The New Stack and Cloudflare blogs + Hacker News (SRE topics); CISA CVEs only if INCLUDE_CVE=1.
If ANTHROPIC_API_KEY is set, Claude writes the post from those facts only;
otherwise a plain template is used. Nothing is posted here: the output goes to post.py via
.github/workflows/daily.yml.
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request

KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
HN_URL = "https://hn.algolia.com/api/v1/search?tags=story&numericFilters=created_at_i>{since},points>25&query={q}"
# SRE-focused: reliability, observability, Kubernetes and platform tooling
TOPICS = ["SRE", "site reliability", "observability", "OpenTelemetry", "kubernetes", "platform engineering",
          "GitOps", "eBPF", "OpenTofu", "incident postmortem", "chaos engineering", "AIOps", "service mesh", "SLO"]
BLOCKED_HOSTS = {"twitter.com", "x.com", "t.co"}
# HN search is loose, so an item must also mention one of these in its title
KEYWORDS = ["sre", "reliability", "observability", "opentelemetry", "otel", "kubernetes", "k8s", "platform engineering",
            "gitops", "ebpf", "opentofu", "terraform", "postmortem", "post-mortem", "outage", "incident", "chaos",
            "aiops", "service mesh", "slo", "prometheus", "grafana", "argo", "flux", "helm", "docker", "container",
            "devops", "infrastructure", "cloud native", "cncf", "linux", "on-call", "monitoring", "tracing"]


def relevant(title):
    words = title.lower().replace("-", " ")
    return any(re.search(r"\b" + re.escape(k) + r"s?\b", words) for k in KEYWORDS)  # whole words only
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


def tech(days=5):
    since = int((dt.datetime.now() - dt.timedelta(days=days)).timestamp())
    seen, out = set(), []
    for q in TOPICS:
        try:
            hits = get(HN_URL.format(since=since, q=urllib.parse.quote(q)))["hits"]
        except Exception:
            continue
        for h in hits:
            if relevant(h["title"]) and h["objectID"] not in seen and h.get("url") and (urllib.parse.urlparse(h["url"]).hostname or "").removeprefix("www.") not in BLOCKED_HOSTS:
                seen.add(h["objectID"])
                out.append({"title": h["title"], "url": h["url"], "points": h["points"]})
    out.sort(key=lambda x: -x["points"])
    # official blogs first (on-topic, recent), then the best Hacker News finds;
    # anything already posted (SEEN_FILE, one URL per line) is dropped so days never repeat
    posted = already_posted()
    blogs = [b for b in feeds() if norm(b["url"]) not in posted][:3]
    taken = {norm(b["url"]) for b in blogs} | posted
    return (blogs + [x for x in out if norm(x["url"]) not in taken][:2])[:5]


def norm(url):
    return url.strip().rstrip(".,;)/").lower()


def already_posted():
    path = os.environ.get("SEEN_FILE")
    if not path or not os.path.exists(path):
        return set()
    return {norm(u) for u in open(path, encoding="utf-8").read().split()}


FEEDS = {  # name: (url, needs_keyword_filter)
    "CNCF": ("https://www.cncf.io/feed/", False),
    "Grafana": ("https://grafana.com/blog/index.xml", False),
    "Kubernetes": ("https://kubernetes.io/feed.xml", False),
    "The New Stack": ("https://thenewstack.io/feed/", True),
    "Cloudflare": ("https://blog.cloudflare.com/rss/", True),
}


def feeds(days=7):
    """Recent posts from engineering blogs, newest first. Failures are skipped."""
    import email.utils
    import xml.etree.ElementTree as ET
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    items = []
    for name, (url, filt) in FEEDS.items():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "linkedin-daily"})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
        except Exception:
            continue
        for e in root.iter():
            tag = e.tag.split("}")[-1]
            if tag not in ("item", "entry"):
                continue
            f = {c.tag.split("}")[-1]: c for c in e}
            title = (f["title"].text or "").strip() if "title" in f else ""
            link = f["link"].text.strip() if "link" in f and f["link"].text else (f["link"].get("href") if "link" in f else "")
            date = (f["pubDate"].text if "pubDate" in f else None) or (f["published"].text if "published" in f else None) or (f["updated"].text if "updated" in f else None)
            try:
                when = email.utils.parsedate_to_datetime(date) if date and "," in date else dt.datetime.fromisoformat(date.replace("Z", "+00:00"))
                if when.tzinfo is None:
                    when = when.replace(tzinfo=dt.timezone.utc)
            except Exception:
                continue
            if title and link and when >= cutoff and (not filt or relevant(title)):
                items.append({"title": f"{name}: {title}", "url": link, "points": 0, "when": when})
    items.sort(key=lambda x: x["when"], reverse=True)
    for i in items:
        del i["when"]
    return items


def template(c, t):
    lines = ["Trending in SRE and platform engineering", ""]
    for x in t:
        lines.append(f"- {x['title']} {x['url']}")
    if c:
        lines += ["", "Also exploited in the wild (CISA KEV):"] + [f"- {v['id']}: {v['vendor']} {v['product']}" for v in c]
    lines += ["", "Which of these caught your eye?", "", "#SRE #DevOps #Observability #Kubernetes #PlatformEngineering"]
    return "\n".join(lines)


def with_claude(c, t):
    prompt = (
        "Write one LinkedIn post (max 1300 characters, English, plain text, short paragraphs, "
        "max 5 hashtags at the end) for an SRE about the latest and trending technologies in SRE, observability, Kubernetes and platform engineering, from ONLY these facts (ignore empty sections). "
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
    if len(t) + len(c) < int(os.environ.get("MIN_ITEMS", "2")):
        print("not enough new items, skipping today", file=sys.stderr)
        sys.exit(0)  # empty output = the workflow posts nothing
    try:
        text = with_claude(c, t) if os.environ.get("ANTHROPIC_API_KEY") else template(c, t)
    except Exception as e:  # fall back rather than lose the day's draft
        print(f"claude failed: {e}", file=sys.stderr)
        text = template(c, t)
    print(text)
