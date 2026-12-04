#!/usr/bin/env python3
"""Publish an approved draft to LinkedIn. Usage: post.py <file-with-post-text>

Env: LINKEDIN_ACCESS_TOKEN, LINKEDIN_PERSON_ID (the id in urn:li:person:<id>).
Prints the new post URN on success.
"""
import json
import os
import sys
import urllib.error
import urllib.request

text = open(sys.argv[1], encoding="utf-8").read().strip()
if not text or len(text) > 3000:
    sys.exit(f"refusing to post: length {len(text)}")

payload = {
    "author": f"urn:li:person:{os.environ['LINKEDIN_PERSON_ID']}",
    "lifecycleState": "PUBLISHED",
    "specificContent": {"com.linkedin.ugc.ShareContent": {
        "shareCommentary": {"text": text}, "shareMediaCategory": "NONE"}},
    "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
}
req = urllib.request.Request(
    "https://api.linkedin.com/v2/ugcPosts", json.dumps(payload).encode(),
    {"Authorization": "Bearer " + os.environ["LINKEDIN_ACCESS_TOKEN"],
     "X-Restli-Protocol-Version": "2.0.0", "Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=30) as r:
        print(r.headers.get("x-restli-id") or json.load(r).get("id"))
except urllib.error.HTTPError as e:
    sys.exit(f"LinkedIn {e.code}: {e.read().decode()[:500]}")
