import tempfile
import io
import unittest
from unittest.mock import patch

import requests


class ResearchTests(unittest.TestCase):
    def test_mislabeled_plain_text_robots_is_accepted_but_binary_pages_are_not(self):
        from research import get_public, ResearchError
        def response():
            result = requests.Response()
            result.status_code = 200
            result.headers['Content-Type'] = 'application/octet-stream'
            result.raw = io.BytesIO(b'User-agent: *\nAllow: /\n')
            return result
        with patch('research.resolve_public', return_value=['93.184.216.34']), patch('research.requests.Session.get', side_effect=lambda *a, **k: response()):
            self.assertIn('Allow: /', get_public('https://example.com/robots.txt')[1])
            with self.assertRaises(ResearchError): get_public('https://example.com/download')

    def test_public_urls_are_normalized_but_unsafe_inputs_are_rejected(self):
        from research import normalize_url, ResearchError
        self.assertEqual(normalize_url("example.com/about#team"), "https://example.com/about")
        for url in ["file:///etc/passwd", "https://a:b@example.com", "http://localhost", "http://127.0.0.1", "http://[::1]", "http://169.254.169.254", "https://example.com:22", "http://2130706433", "http://foo.local", "http://224.0.0.1", "http://[ff02::1]", "http://[fec0::1]"]:
            with self.subTest(url=url), self.assertRaises(ResearchError):
                normalize_url(url)

    def test_oversized_response_is_rejected_while_streaming(self):
        from research import get_public, ResearchError
        response = requests.Response()
        response.status_code = 200
        response.raw = io.BytesIO(b'x' * 2_000_001)
        response.headers['Content-Type'] = 'text/html'
        with patch('research.resolve_public', return_value=['93.184.216.34']), patch('research.requests.Session.get', return_value=response):
            with self.assertRaisesRegex(ResearchError, 'size'):
                get_public('https://example.com/')

    def test_dns_rejects_a_mixed_public_private_answer(self):
        from research import resolve_public, ResearchError
        answers = [(2, 1, 6, "", ("93.184.216.34", 443)), (2, 1, 6, "", ("10.1.1.1", 443))]
        with patch("research.socket.getaddrinfo", return_value=answers), self.assertRaises(ResearchError):
            resolve_public("example.com", 443)

    def test_html_keeps_evidence_removes_clutter_and_only_discovers_relevant_links(self):
        from research import parse_page
        html = '<title>Example</title><nav>Navigation</nav><script>bad()</script><h1>Business software</h1><p>We provide inventory tools for retailers.</p><p>We provide inventory tools for retailers.</p><a href="/products">Products</a><a href="https://evil.com/about">About</a><a href="/contact">Contact</a>'
        title, text, links = parse_page(html, "https://example.com/")
        self.assertEqual(title, "Example")
        self.assertEqual(text.count("We provide"), 1)
        self.assertNotIn("Navigation", text)
        self.assertNotIn("bad()", text)
        self.assertEqual(links, ["https://example.com/products"])

    def test_redirect_to_private_address_is_rejected_before_second_request(self):
        from research import get_public, ResearchError
        response = requests.Response()
        response.raw = io.BytesIO()
        response.status_code = 302
        response.headers["Location"] = "http://127.0.0.1/admin"
        with patch("research.resolve_public", return_value=["93.184.216.34"]), patch("research.requests.Session.get", return_value=response) as get:
            with self.assertRaises(ResearchError):
                get_public("https://example.com/")
        self.assertEqual(get.call_count, 1)

    def test_robots_disallow_prevents_page_fetch(self):
        from research import fetch_pages, ResearchError
        with tempfile.TemporaryDirectory() as folder, patch("research.get_public", return_value=("https://example.com/robots.txt", "User-agent: *\nDisallow: /", 200)) as get:
            with self.assertRaisesRegex(ResearchError, "robots"):
                fetch_pages("example.com", "S", data_dir=folder)
        self.assertEqual(get.call_count, 1)

    def test_sources_have_stable_ids_and_cache_retains_original_date(self):
        from research import fetch_pages
        html = "<h1>Example software</h1><p>" + "Inventory tools for retail companies. " * 12 + '</p><a href="/products">Products</a>'
        def fetch(url, **kwargs):
            if url.endswith("robots.txt"):
                return url, "User-agent: *\nAllow: /", 200
            return url, html, 200
        with tempfile.TemporaryDirectory() as folder, patch("research.get_public", side_effect=fetch):
            result = fetch_pages("example.com", "S", data_dir=folder)
            self.assertEqual([s["id"] for s in result["sources"]], ["S1", "S2"])
            with patch("research.get_public", side_effect=AssertionError("offline")):
                cached = fetch_pages("example.com", "S", data_dir=folder, use_cache=True)
            self.assertTrue(cached["cached"])
            self.assertEqual(cached["sources"][0]["fetched_at"], result["sources"][0]["fetched_at"])

    def test_empty_and_timeout_produce_actionable_errors(self):
        from research import fetch_pages, ResearchError
        for failure in [requests.Timeout(), None]:
            def fetch(url, **kwargs):
                if url.endswith("robots.txt"):
                    return url, "", 404
                if failure is not None:
                    raise failure
                return url, "<html><script>only javascript</script></html>", 200
            with tempfile.TemporaryDirectory() as folder, patch("research.get_public", side_effect=fetch):
                with self.assertRaisesRegex(ResearchError, "official source|source text"):
                    fetch_pages("example.com", "P", data_dir=folder)

    def test_security_challenge_is_not_accepted_as_company_evidence(self):
        from research import fetch_pages, ResearchError
        html = '<title>Security check</title><h1>Verify you are human</h1><p>' + 'Please enable JavaScript to continue. ' * 20 + '</p>'
        def fetch(url, **kwargs):
            return (url, "", 404) if url.endswith("robots.txt") else (url, html, 200)
        with tempfile.TemporaryDirectory() as folder, patch("research.get_public", side_effect=fetch), self.assertRaisesRegex(ResearchError, "security|challenge"):
            fetch_pages("example.com", "P", data_dir=folder)

    def test_pasted_source_stays_labeled_and_total_text_is_bounded(self):
        from research import fetch_pages
        html = '<h1>Products</h1><p>' + 'Retail inventory tools. ' * 400 + '</p><a href="/products">Products</a><a href="/about">About</a>'
        def fetch(url, **kwargs):
            return (url, "", 404) if url.endswith("robots.txt") else (url, html, 200)
        with tempfile.TemporaryDirectory() as folder, patch("research.get_public", side_effect=fetch):
            result = fetch_pages("example.com", "S", pasted={"url": "https://example.com/services", "text": "Actual source excerpt. " * 300}, data_dir=folder)
        self.assertLessEqual(sum(len(s['text']) for s in result['sources']), 12000)
        self.assertEqual(result['sources'][-1]['origin'], 'user-provided, not fetched')
        self.assertIsNone(result['sources'][-1]['fetched_at'])
