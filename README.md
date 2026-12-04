# linkedin-daily

Daily LinkedIn post from CISA KEV (new exploited CVEs) and Hacker News (new tech), published automatically with no review.

Flow: the `daily-post` workflow (07:00 Mauritius) builds the post and publishes it on LinkedIn straight away through the official API. Each run leaves a closed issue (label `posted`) as a log, or an open issue labelled `failed` with the error. `site/index.html` (GitHub Pages) lists that log.

## Setup

1. Create a LinkedIn app at developer.linkedin.com (needs a Company Page to associate), add the products "Share on LinkedIn" and "Sign In with LinkedIn using OpenID Connect", and register the redirect URI `http://localhost:8765/callback`.
2. On your machine: `LINKEDIN_CLIENT_ID=... LINKEDIN_CLIENT_SECRET=... python3 scripts/auth.py`.
3. Repo Settings > Secrets > Actions: `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_PERSON_ID` (and optionally `ANTHROPIC_API_KEY` for better wording; without it a plain template is used).
4. Settings > Pages > deploy from the `main` branch `/site` folder (needs a public repo on a free plan).
5. Run the `daily-post` workflow once manually to test (this really posts).

The token lasts 60 days. When it expires the run fails and opens a `failed` issue; re-run step 2 and update the secret.

Because nothing is reviewed, the generator only uses facts it fetched and must not include employer or client names. To pause posting, disable the `daily-post` workflow in the Actions tab.
