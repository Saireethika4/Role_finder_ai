# Role Finder AI

## Start locally

Run start.bat from this directory on Windows with Docker Desktop running.
The React interface and FastAPI share the existing SQLite database and a single
agent process on loopback ports 8501 and 8000. Open http://127.0.0.1:8501.
Keep the terminal open. No keys are required. Keep .env and role_finder.db private.

    python -m pip install -r requirements.txt
    docker compose up -d searxng
    python serve.py

The compiled interface is in frontend/dist. To rebuild after changing the React
sources, run npm ci and npm run build from frontend using Node.js 24.
The original Streamlit interface is still available separately via
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502.
Use the primary interface for running searches.

[Dashboard](http://127.0.0.1:8501) ? [API documentation](http://127.0.0.1:8000/docs)
? [Search service](http://127.0.0.1:8080)

Keep services on loopback. The local API has no account authentication.
Stop Python servers with Ctrl+C in their terminal. Stop search with
'docker compose stop searxng'. The Docker service uses an automatic restart policy.

## Find and review people

1. In Find People add companies and roles or upload UTF-8 CSV.
   The company and role columns form a deduplicated cross product. A missing column
   uses the corresponding text box. Check the preview before starting.
2. Click Start Agent once. Agent Monitor shows progress and logs. Stop takes effect
   after any outstanding request. Use one run at a time across the UI and API.
3. Results shows candidate IDs, evidence and links. The agent reads indexed
   LinkedIn headlines and snippets only. It never signs in or fetches profile pages.
   Missing or ambiguous links stay blank. A rule-based match may be wrong.
   Automated verification requires distinct publishing domains and supporting
   evidence. Shared or outdated reports can still mislead. Check the evidence.
4. Pending matches appear in Review Queue. Edits reset automatic confidence.
   A human approval explicitly overrides automatic verification. Provider errors
   are listed separately from successful searches with no match.
5. Use Export all to Excel in Search Results. It includes All Results,
   Verified Matches, Needs Review, Not Found and a summary sheet called Info.
6. API & Integrations shows provider readiness, request counts and fallback history.
   Counts are recorded per task. Prior database rows retain their historical counts.
   Cached people can be reused for RESULT_FRESHNESS_DAYS. Set this to 0 and
   restart to recheck fresh matches. Searches and public pages have a separate
   CACHE_TTL_HOURS setting. Local files contain personal data and evidence.

Example CSV

    company,role
    Microsoft,CEO
    Infosys,CTO
    Zoho,Head of HR
    ,Marketing Director

## Cost and connectivity

LOCAL_ONLY=true is the default. Only loopback search and model providers are enabled.
SearXNG still sends queries to public search engines and the agent fetches public
web pages. OFFLINE=true restricts lookup to local cached data and local models.
For fully offline use start the two Python services without Docker downloads.
Ollama is optional. Install a local model matching OLLAMA_MODEL for model assistance.
Without it, the agent uses deterministic title expansion, extraction and scoring.

Leave hosted providers off for a zero-cost setup. The application cannot inspect
a remote account billing plan. To use a hosted provider, first confirm that billing
and overages are disabled and the selected model or endpoint is eligible. Set
LOCAL_ONLY=false, the corresponding PROVIDER_API_KEY and PROVIDER_FREE_ONLY=true
in .env. Use GEMINI, GROQ, OPENROUTER, TAVILY or EXA in place of PROVIDER.
Only enable providers with a hard free allowance. Set GEMINI_MODEL, GROQ_MODEL
or OPENROUTER_FREE_MODEL to an eligible model. OpenRouter requires a :free suffix.
No billing settings are changed. Restart both servers after changing configuration.

## Local API

POST /plan and POST /run accept JSON like {"companies":["Infosys"],"roles":["CEO"]}.
Run waits for the batch to finish. POST /stop with {} requests cancellation of an
API run. The dashboard uses POST /agent/start and polls GET /agent. The UI and API share cancellation. GET /health, GET /results
and GET /export.xlsx read the shared SQLite database.

## Verification

    python -m pytest -q
    python tests/ui_check.py

The browser test uses headless Edge on Windows and Chromium elsewhere.
It creates an isolated database, mock providers and a temporary download.
The automated tests do not validate live credentials or third-party model availability.

## Workspace preferences

Appearance and search defaults are local to this browser. Standard searches reuse
recent records. Refresh mode skips result and response caches. Indexed profiles
mode limits evidence to public profile headlines and snippets. A higher confidence
threshold adds a review gate. Lowering it never removes independent-source checks.
Activity and coverage use the latest job per company and role. Date filters apply
to job updates and candidate checks. Usage counters are lifetime totals.
Saved keys are stored in Windows Credential Manager on the server machine.
Keys alone never enable hosted providers. Set the free-only flags described above
and restart only when the account has hard billing limits. Host checks do not run
inference or paid searches. Exa only checks host availability.
