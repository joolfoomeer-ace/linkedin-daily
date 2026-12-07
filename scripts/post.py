#!/usr/bin/env python3
"""Publish a post to LinkedIn. Usage: post.py <file-with-post-text>

Two modes:
- MAKE_WEBHOOK_URL set: send {"text": ...} to a Make (or Zapier) webhook that posts to your
  personal profile. Optional MAKE_API_KEY is sent as the x-make-apikey header.
- otherwise: call the LinkedIn API directly (LINKEDIN_ACCESS_TOKEN, LINKEDIN_PERSON_ID).
Prints a short confirmation (post URN, or "sent-to-webhook") on success.
"""
import json
import os
import sys
import urllib.error
import urllib.request

text = open(sys.argv[1], encoding="utf-8").read().strip()
if not text or len(text) > 3000:
    sys.exit(f"refusing to post: length {len(text)}")


def send(req):
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()[:500]}")


hook = os.environ.get("MAKE_WEBHOOK_URL")
if hook:
    headers = {"Content-Type": "application/json"}
    if os.environ.get("MAKE_API_KEY"):
        headers["x-make-apikey"] = os.environ["MAKE_API_KEY"]
    # Make's LinkedIn module uses "little text" format: reserved characters must be
    # backslash-escaped or LinkedIn truncates the post. '#' is left alone so hashtags work.
    escaped = "".join("\\" + c if c in "|{}@[]()<>\\*_~" else c for c in text)
    r = send(urllib.request.Request(hook, json.dumps({"text": escaped}).encode(), headers))
    print(f"sent-to-webhook ({r.status})")
else:
    payload = {
        "author": f"urn:li:person:{os.environ['LINKEDIN_PERSON_ID']}",
        "lifecycleState": "PUBLISHED",
        "specificContent": {"com.linkedin.ugc.ShareContent": {
            "shareCommentary": {"text": text}, "shareMediaCategory": "NONE"}},
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
    }
    r = send(urllib.request.Request(
        "https://api.linkedin.com/v2/ugcPosts", json.dumps(payload).encode(),
        {"Authorization": "Bearer " + os.environ["LINKEDIN_ACCESS_TOKEN"],
         "X-Restli-Protocol-Version": "2.0.0", "Content-Type": "application/json"}))
    print(r.headers.get("x-restli-id") or "posted")
