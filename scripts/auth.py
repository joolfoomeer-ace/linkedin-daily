#!/usr/bin/env python3
"""One-time (every ~60 days) local OAuth helper: prints access token + person id.

Run on your own machine, never in CI:
  LINKEDIN_CLIENT_ID=... LINKEDIN_CLIENT_SECRET=... python3 scripts/auth.py
Redirect URI to register in the LinkedIn app: http://localhost:8765/callback
Then store the output as GitHub secrets LINKEDIN_ACCESS_TOKEN / LINKEDIN_PERSON_ID.
"""
import http.server
import json
import os
import secrets
import urllib.parse
import urllib.request
import webbrowser

CID, SECRET = os.environ["LINKEDIN_CLIENT_ID"], os.environ["LINKEDIN_CLIENT_SECRET"]
REDIRECT = "http://localhost:8765/callback"
state = secrets.token_urlsafe(16)
result = {}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if q.get("state") == [state] and "code" in q:
            result["code"] = q["code"][0]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"You can close this tab.")

    def log_message(self, *a):
        pass


url = "https://www.linkedin.com/oauth/v2/authorization?" + urllib.parse.urlencode({
    "response_type": "code", "client_id": CID, "redirect_uri": REDIRECT,
    "state": state, "scope": "openid profile w_member_social"})
print("Open this URL if the browser does not start:\n" + url)
webbrowser.open(url)
srv = http.server.HTTPServer(("localhost", 8765), H)
while "code" not in result:
    srv.handle_request()

tok = json.load(urllib.request.urlopen(urllib.request.Request(
    "https://www.linkedin.com/oauth/v2/accessToken", urllib.parse.urlencode({
        "grant_type": "authorization_code", "code": result["code"], "redirect_uri": REDIRECT,
        "client_id": CID, "client_secret": SECRET}).encode())))
me = json.load(urllib.request.urlopen(urllib.request.Request(
    "https://api.linkedin.com/v2/userinfo", headers={"Authorization": "Bearer " + tok["access_token"]})))
print(f"\nLINKEDIN_PERSON_ID={me['sub']}\nLINKEDIN_ACCESS_TOKEN={tok['access_token']}\nexpires in {tok['expires_in'] // 86400} days")
