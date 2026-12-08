"""Minimal GitHub API client. Standard library only."""
import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
USER_AGENT = "trending-collector"


class RateLimited(Exception):
    """Raised when the remaining quota is below the caller's reserve."""


def token():
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        return tok
    try:  # local development: reuse the GitHub CLI login
        out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


class Client:
    def __init__(self, tok=None, reserve=50):
        self.token = tok if tok is not None else token()
        self.reserve = reserve  # stop before the quota is fully spent
        self.remaining = {}  # resource name -> requests left

    def _request(self, method, url, body=None, tries=5):
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": USER_AGENT,
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(tries):
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    self._note(resp.headers)
                    return resp.status, json.loads(resp.read() or b"null"), resp.headers
            except urllib.error.HTTPError as err:
                self._note(err.headers)
                text = err.read().decode("utf-8", "replace")
                if err.code in (403, 429):
                    retry = err.headers.get("Retry-After")
                    if retry and int(retry) <= 120:
                        time.sleep(int(retry) + 1)
                        continue
                    if err.headers.get("X-RateLimit-Remaining") == "0":
                        raise RateLimited(url) from None
                    if "secondary rate limit" in text.lower():
                        time.sleep(30 * (attempt + 1))
                        continue
                if err.code in (500, 502, 503, 504):
                    time.sleep(2 ** attempt)
                    continue
                return err.code, None, err.headers
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                time.sleep(2 ** attempt)
        return 599, None, {}

    def _note(self, headers):
        res, left = headers.get("X-RateLimit-Resource"), headers.get("X-RateLimit-Remaining")
        if res and left is not None:
            self.remaining[res] = int(left)

    def check(self, resource):
        """Raise RateLimited when the known quota for `resource` is nearly spent."""
        left = self.remaining.get(resource)
        if left is not None and left <= self.reserve:
            raise RateLimited(resource)

    def get(self, path, **params):
        url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
        return self._request("GET", url)

    def graphql(self, query, variables=None):
        self.check("graphql")
        status, body, _ = self._request("POST", API + "/graphql", {"query": query, "variables": variables or {}})
        if status != 200 or body is None:
            raise RuntimeError(f"GraphQL request failed with HTTP {status}")
        if any(e.get("type") == "RATE_LIMITED" for e in body.get("errors") or []):
            raise RateLimited("graphql")
        return body
