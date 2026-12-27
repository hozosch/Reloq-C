"""Build-only GitHub token scope for refreshing community dictionaries."""
import os
import unittest
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request

import build_synth


class DictionaryBuildAuthentication(unittest.TestCase):
    def test_token_is_limited_to_unredirected_github_api_requests(self):
        with mock.patch.dict(os.environ, {"RELOQ_BUILD_GITHUB_TOKEN": "test-token"}):
            with mock.patch.object(build_synth, "urlopen", return_value=object()) as fetch:
                api = Request("https://api.github.com/repos/example/example/branches/master")
                raw = Request("https://raw.githubusercontent.com/example/example/master/file")
                impostor = Request("https://api.github.com.example.org/file")
                insecure = Request("http://api.github.com/file")
                for req in (api, raw, impostor, insecure):
                    build_synth._build_dictionary_fetch(req, timeout=8)
                self.assertEqual(fetch.call_count, 4)
                self.assertEqual(api.get_header("Authorization"), "Bearer test-token")
                self.assertNotIn("Authorization", api.headers)
                self.assertEqual(api.unredirected_hdrs["Authorization"], "Bearer test-token")
                for req in (raw, impostor, insecure):
                    self.assertIsNone(req.get_header("Authorization"))

    @mock.patch.object(build_synth.time, "sleep")
    @mock.patch.object(build_synth, "urlopen")
    def test_busy_backend_retries_only_the_same_read(self, fetch, sleep):
        req = Request("https://api.github.com/repos/example/example/branches/master")
        response = object()
        fetch.side_effect = [HTTPError(req.full_url, code, "busy", {}, None)
                             for code in (503, 502)] + [response]
        self.assertIs(build_synth._build_dictionary_fetch(req, timeout=8), response)
        self.assertEqual(fetch.call_args_list, [mock.call(req, timeout=8)] * 3)
        self.assertEqual(sleep.call_count, 2)

    @mock.patch.object(build_synth.time, "sleep")
    def test_build_still_fails_on_unavailable_snapshot(self, sleep):
        req = Request("https://api.github.com/repos/example/example/branches/master")
        for code, count in ((504, 3), (403, 1), (404, 1)):
            failures = [HTTPError(req.full_url, code, "unavailable", {}, None)
                        for _ in range(count)]
            with mock.patch.object(build_synth, "urlopen", side_effect=failures) as fetch:
                with self.assertRaises(HTTPError) as caught:
                    build_synth._build_dictionary_fetch(req, timeout=8)
                self.assertIs(caught.exception, failures[-1])
                self.assertEqual(fetch.call_count, count)
        self.assertEqual(sleep.call_count, 2)

    def test_no_token_preserves_anonymous_requests(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with mock.patch.object(build_synth, "urlopen", return_value=object()):
                req = Request("https://api.github.com/repos/example/example/branches/master")
                build_synth._build_dictionary_fetch(req, timeout=8)
                self.assertIsNone(req.get_header("Authorization"))


if __name__ == "__main__":
    unittest.main()
