# Shell end-to-end checks

These checks verify the shipped recruiter shell with Chromium and axe-core.

Playwright starts an isolated backend and frontend preview server for each run.
Frontend and backend ports default to `4173` and `8100`; override them with
`PLAYWRIGHT_FRONTEND_PORT` and `PLAYWRIGHT_BACKEND_PORT`. Existing servers are
never reused.

The backend receives a temporary SQLite path created with `mkdtemp`; Playwright
removes that directory during global teardown. The preview server proxies API
requests to the isolated backend through `CAST_API_PROXY_TARGET`.

Full assessment journeys are intentionally outside this smoke scope and remain
deferred to CAST-37.
