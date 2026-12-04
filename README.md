# linkedin-daily

Daily LinkedIn draft from CISA KEV (new exploited CVEs) and Hacker News (new tech), published only after you approve it.

Flow: `daily.yml` (07:00 Mauritius) builds a draft and opens an issue -> you edit it -> add the label `approved` -> `post.yml` publishes it through the official LinkedIn API and closes the issue. `site/index.html` (GitHub Pages) lists the queue.

## Setup

1. Create a LinkedIn app at developer.linkedin.com (needs a Company Page to associate), add the products "Share on LinkedIn" and "Sign In with LinkedIn using OpenID Connect", and register the redirect URI `http://localhost:8765/callback`.
2. On your machine: `LINKEDIN_CLIENT_ID=... LINKEDIN_CLIENT_SECRET=... python3 scripts/auth.py`.
3. Repo Settings > Secrets > Actions: `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_PERSON_ID` (and optionally `ANTHROPIC_API_KEY` for better wording; without it a plain template is used).
4. Settings > Pages > deploy from the `main` branch `/site` folder (needs a public repo on a free plan; drafts are public anyway once posted).
5. Run the `daily-draft` workflow once manually to test.

The token lasts 60 days; a failed post comments on the issue when it expires. Re-run step 2 and update the secret.

Rules: only the repo owner's `approved` label publishes; the generator uses only the facts it fetched and must not include employer or client names, so still read each draft before approving.
