"""Read-only search readiness probe; no inference or paid-provider calls."""
import argparse
import datetime as dt
import json
import os
import urllib.error
import urllib.parse
import urllib.request

MAX_BYTES = 2_000_000


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get(url, headers=None, timeout=8):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("https_required")
    try:
        req = urllib.request.Request(url, headers=headers or {})
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                return response.status, None, "response_too_large"
            return response.status, data, None
    except urllib.error.HTTPError as error:
        return error.code, None, "http_error"
    except (OSError, ValueError):
        return None, None, "transport_error"


def payload(body):
    try:
        obj = json.loads(body or b"")
        return obj if isinstance(obj, dict) else {}
    except (ValueError, UnicodeError):
        return {}


def collect(search_base, gonka_base, key=None, reader=get):
    code, body, error = reader(search_base.rstrip("/") + "/health")
    result = {
        "observed_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "searxng": {"edge_http": code, "edge_state": "reachable" if code == 200 and not error else "unknown",
                    "query_state": "not_tested"},
        "gonka": {},
    }
    if key:
        query_url = search_base.rstrip("/") + "/search?" + urllib.parse.urlencode(
            {"q": "Python official documentation", "format": "json", "safesearch": 1})
        code, body, error = reader(query_url, {"X-AIMETON-Search-Key": key})
        data = payload(body)
        items = data.get("results")
        valid = [item for item in items if isinstance(item, dict) and
                 isinstance(item.get("url"), str) and item["url"].startswith(("https://", "http://"))] if isinstance(items, list) else []
        unresponsive = data.get("unresponsive_engines")
        state = "unavailable"
        if code == 200 and isinstance(items, list) and not error:
            state = "degraded" if valid and unresponsive else ("success" if valid else ("unavailable" if unresponsive or items else "empty"))
        result["searxng"].update(query_http=code, query_state=state,
                                 result_count=len(valid), upstream_failure_count=len(unresponsive) if isinstance(unresponsive, list) else None)
    if not gonka_base:
        result.pop("gonka")
        return result
    code, body, error = reader(gonka_base.rstrip("/") + "/v1/plugins")
    plugins = payload(body).get("plugins")
    result["gonka"]["catalog_http"] = code
    result["gonka"]["plugins"] = [p["id"] for p in plugins if isinstance(p, dict) and p.get("id") in
        {"web", "file-parser", "response-healing", "privacy-sanitization"}] if isinstance(plugins, list) else []
    code, body, error = reader(gonka_base.rstrip("/") + "/v1/web-search/engines")
    data = payload(body)
    engines = data.get("engines")
    observed = []
    if isinstance(engines, list):
        for e in engines:
            if isinstance(e, dict) and isinstance(e.get("name"), str) and len(e["name"]) <= 64:
                observed.append({k: e.get(k) for k in ("name", "ok_count", "fail_count", "last_ok_at", "last_fail_at")
                                 if k == "name" or e.get(k) is None or type(e.get(k)) is int})
    result["gonka"].update(engines_http=code, enabled=data.get("enabled") is True,
                           passive_observations=observed, web_execution="not_tested")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authenticated-query", action="store_true", help="Run one synthetic query with existing key")
    parser.add_argument("--include-gonka-metadata", action="store_true",
                        help="Also request passive broker metadata (no search)")
    args = parser.parse_args()
    key = os.environ.get("SEARCH_API_KEY") if args.authenticated_query else None
    if args.authenticated_query and not key:
        parser.error("SEARCH_API_KEY is required for authenticated query")
    # These are service-owned endpoints, not caller-provided query URLs.
    print(json.dumps(collect("https://search.aimeton.ru", "https://gate.joingonka.ai" if args.include_gonka_metadata else None, key),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
