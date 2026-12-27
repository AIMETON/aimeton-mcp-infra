import json
import unittest
from search_probe import collect


class ProbeTest(unittest.TestCase):
    def test_passive_health_is_not_query_success(self):
        def read(url, headers=None):
            if url.endswith("/health"):
                return 200, b"OK", None
            if url.endswith("/v1/plugins"):
                return 200, b'{"plugins":[{"id":"web"}]}', None
            return 200, b'{"enabled":true,"engines":[{"name":"brave","ok_count":0,"fail_count":12}]}', None
        report = collect("https://example.com", "https://example.org", reader=read)
        self.assertEqual(report["searxng"]["query_state"], "not_tested")
        self.assertEqual(report["gonka"]["web_execution"], "not_tested")
        self.assertEqual(report["gonka"]["passive_observations"][0]["fail_count"], 12)

    def test_actual_query_redacts_payload_and_key(self):
        def read(url, headers=None):
            if "/search?" in url:
                self.assertEqual(headers["X-AIMETON-Search-Key"], "SECRET")
                return 200, b'{"results":[{"url":"https://example.com","content":"SECRET"}],"unresponsive_engines":[["a","timeout"]]}', None
            return None, None, "transport_error"
        report = collect("https://example.com", "https://example.org", "SECRET", read)
        self.assertEqual(report["searxng"]["query_state"], "degraded")
        self.assertEqual(report["searxng"]["result_count"], 1)
        self.assertNotIn("SECRET", json.dumps(report))

    def test_own_only_no_upstream_success(self):
        calls = []
        def read(url, headers=None):
            calls.append(url)
            return 200, b'{"results":[],"unresponsive_engines":[["a","timeout"]]}', None
        report = collect("https://search.aimeton.ru", None, "test", read)
        self.assertNotIn("gonka", report)
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(u.startswith("https://search.aimeton.ru/") for u in calls))
        self.assertEqual(report["searxng"]["query_state"], "unavailable")

    def test_malformed_and_empty_are_distinct(self):
        for data, state in [(b"malformed", "unavailable"), (b'{"results":[]}', "empty")]:
            def read(url, headers=None):
                return 200, data, None
            self.assertEqual(collect("https://example.com", "https://example.org", "key", read)["searxng"]["query_state"], state)


if __name__ == "__main__":
    unittest.main()
