import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from urllib.parse import urljoin


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href")
        if href is not None and (tag == "a" or dict(attrs).get("rel") in ("icon", "stylesheet")):
            self.hrefs.append(href)


class BuildTest(unittest.TestCase):
    def test_404_links_resolve_from_missing_nested_page(self):
        cases = [
            ("", "", "https://trending.co/"),
            ("", "mitchellfarley/trending", "https://trending.co/"),
            ("", "user/fork-name", "https://user.github.io/fork-name/"),
            ("", "user/user.github.io", "https://user.github.io/"),
            ("https://example.com/group/trending/", "user/fork-name",
             "https://example.com/group/trending/"),
            ("https://example.com/", "user/fork-name", "https://example.com/"),
        ]
        for site_url, repository, home in cases:
            with self.subTest(site_url=site_url, repository=repository), tempfile.TemporaryDirectory() as tmp:
                env = dict(os.environ, TRENDING_SITE_URL=site_url, GITHUB_REPOSITORY=repository)
                out = Path(tmp) / "dist"
                subprocess.run([sys.executable, "-m", "trending", "--data", tmp, "build", "--out", str(out)],
                               check=True, capture_output=True, env=env)
                links = Links()
                links.feed((out / "404.html").read_text(encoding="utf-8"))
                for missing in ("missing/deep/page", "missing/deep/page/"):
                    resolved = [urljoin(home + missing, href) for href in links.hrefs]
                    self.assertEqual(resolved.count(home), 2)  # brand and body links
                    for target in ("style.css", "favicon.svg", "collections/"):
                        self.assertIn(home + target, resolved)
