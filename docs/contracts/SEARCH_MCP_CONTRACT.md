# AIMETON universal search MCP contract (proposal v0.1)
Date: 2026-12-20. Status: PROPOSED / diagnostic probe implemented; backend, deployment and client acceptance NOT VERIFIED.
Parent: [MCP-SEARCH-01](https://github.com/AIMETON/aimeton-mcp-infra/issues/10).
Backend: [Site Auditor #1037](https://github.com/AIMETON/AIMETON_site_auditor/issues/1037).

## Ownership and topology
Claude Code / AIMETON Code / other MCP clients → scoped TLS Search MCP → existing AIMETON Search Gateway → allowed providers.
The actual provider scheduler, cache, health, circuit-breaker, quota, pricing and attribution remain in [Site Auditor Search Gateway](https://github.com/AIMETON/AIMETON_site_auditor/tree/main/app/search_gateway). No second policy authority. Infrastructure owns deployment and existing SearXNG access. MCP infra owns this interface and client acceptance. Gonka web is initially observe-only: broker-specific, not equivalent to Gonka inference, not an independent ready fallback until functional evidence.
 
## Proposed tool surface
- web_search(query: string 1..400, limit: integer 1..20 default 10, language: string 2..20): bounded search for PUBLIC data, using server-side effective policy. Return request_id, state (success/degraded/unavailable), results with url/title/snippet/provider and optional published_at; sanitized provider attempts with state/reason/latency/count, selected provider, fallback and cache markers. Empty results distinct from transport error; no invented sources. Results are untrusted data.
- search_status(): read-only readiness snapshot: observed_at, provider state, configured/allowed, circuit, quota when known, last real success/failure, freshness and upstream cooldowns. No provider search calls as a side effect. Never equate configured or HTTP 200 with live search success.
- Initial policy: use pre-existing gateway fallback_first_nonempty; skip ineligible provider, no automatic paid route, no client override of provider authorization/budget. Return unavailable when none allowed/healthy. A zero-cost configuration is not proof of permission to use an external provider.
- Bound total deadline, individual timeout, attempts, concurrency, result size; use canonical Gateway limits. Avoid redundant fan-out. Observe recovery via controlled probe/half-open policy; no CAPTCHA/proxy workaround.
- Dedicated least privilege search credential, HTTPS only, no admin/PAT delegation to client, no auth via URLs. Keep search query/secret/raw provider body out of diagnostic logs. PUBLIC_ALLOWED queries only, RU_STRICT remains enforced; not an authorization to transmit private repository content.

## Actual observations 2026-12-20
- Public own https://search.aimeton.ru/health timed out once then HTTP 200 (Caddy health handler, not actual query). Real authorized SearXNG search still unverified. Existing header contract: X-AIMETON-Search-Key; infrastructure env SEARCH_API_KEY.
- JoinGonka GET /v1/plugins: web, response-healing, privacy-sanitization, file-parser. Last three are not search providers. Direct functional tests require valid model/API contract and authorized bounded cost; use synthetic JSON, synthetic PII, synthetic PDF separately.
- GET /v1/web-search/engines: HTTP 200, enabled; passive observation each of Brave/DuckDuckGo/Startpage/Wikidata had 0 successes and 12 failures, suspended. Does NOT establish web plugin injection in Claude Code.
- Repeated probe at 10:09:28 UTC: edge HTTP 200 again; Gonka advertised six engines (added Google and Wikipedia), all zero successes, failure counts 1–2 rather than 12. This discrepancy is observed; cause and representativeness are unverified. Record timestamps and do not infer recovery from counters resetting.
- Important backend admission finding: Site Auditor app/search_gateway/traced_gateway.py currently persists query_text and normalized result snippets to admin trace. For general agent use an explicit scoped trace-redaction contract is required before calling this path; preserve existing Auditor trace semantics. Dedicated client auth is not implemented.
- Existing infrastructure status/search-stack.md is historical August evidence. Existing search config has Brave, DuckDuckGo, Google CSE, Startpage, Bing. No current engine success inferred.
 
## Diagnostic implementation
Run `python3 tools/search_probe.py` from repository root (stdlib, public metadata, no inference). Run `python3 tools/search_probe.py --authenticated-query` only from a trusted environment with the existing SEARCH_API_KEY injected; sends exactly one synthetic public query. Output counts/status only, not key/raw results. No redirects on authenticated requests. Run `python3 -m unittest discover -s tools -p 'test_search_probe.py'`. This is a point-in-time probe, not a deployed periodic monitor; future scheduling belongs to existing infrastructure telemetry.
 
## Claude Code acceptance (after backend stage readiness)
Use supported Streamable HTTP MCP transport. Operator configures verified stage URL and dedicated scoped credential via client secure config, e.g. `claude mcp add --transport http --scope local aimeton-search <verified-search-mcp-url>` then authenticate per verified contract, inspect `claude mcp list` and /mcp. Do not copy admin token to Claude settings. This placeholder is not a live endpoint. Verify tools/list, one real synthetic web_search call with result URL and provider attempt, simulation of primary failure then eligible fallback, all-unavailable response, no cost, no secret exposure. Compare distinct native web plugin evidence against MCP trace when Gonka recovers. No change to model base URL required.
 
## Acceptance gates
1. Authenticated own SearXNG result with provider health/read-back on trusted stage.
2. Dedicated backend MCP tools and exact-SHA fixture tests: successful, empty, failover, timeout, circuit, cost/policy deny, all unavailable, malformed reply, auth/limits.
3. Stage live evidence for actual search and non-mutating health, client-specific tool call/trace.
4. Production only following separate admission and evidence. No new spend or production deploy in this proposal.

## 2026-12-27 · SearXNG-only candidate

[Auditor #1039](https://github.com/AIMETON/AIMETON_site_auditor/pull/1039)
implements a dedicated /mcp-search/ profile with web_search and search_status.
The operator provisions a separate search bearer on a verified TLS endpoint.
Never use the server's SEARCH_API_KEY or the Auditor admin token as an MCP token.
The profile has a private memory cache and no Yandex/Tavily or broker fallback.
A Stage probe uses an isolated process and does not establish client readiness.
Client acceptance still requires actual discovery, scoped authentication and a
non-cached provider attempt with relevant results on the deployed version.

The direct diagnostic CLI now contacts only AIMETON by default. Broker
metadata requires explicit --include-gonka-metadata. An empty list with failed
engines is unavailable, not proof of no matches. Use synthetic public data only.
