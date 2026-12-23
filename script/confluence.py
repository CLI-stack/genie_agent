#!/usr/bin/env python3
"""
Confluence REST API helper script.

Usage:
  python3 confluence.py get   <page_id>
  python3 confluence.py get   <page_id> --raw        # print raw storage HTML
  python3 confluence.py put   <page_id> <html_file>  # update page body from file
  python3 confluence.py put   <page_id> --stdin      # update page body from stdin
  python3 confluence.py find  <title_search>         # search pages by title
  python3 confluence.py ver   <page_id>              # print current version number only

Credentials are read from env vars or atlassian_env.csh:
  CONFLUENCE_URL        e.g. https://amd.atlassian.net/wiki
  CONFLUENCE_USERNAME   e.g. azman.binbabah@amd.com
  CONFLUENCE_API_TOKEN
"""

import sys
import os
import json
import re
import subprocess
import urllib.request
import urllib.parse
import urllib.error
import base64

# ── credentials ────────────────────────────────────────────────────────────────

def load_credentials():
    url   = os.environ.get("CONFLUENCE_URL")
    user  = os.environ.get("CONFLUENCE_USERNAME")
    token = os.environ.get("CONFLUENCE_API_TOKEN")

    if not all([url, user, token]):
        # Try sourcing atlassian_env.csh
        # Look in same directory as this script first, then fallback to rosenhorn path
        local_env = os.path.join(os.path.dirname(__file__), "atlassian_env.csh")
        fallback_env = os.path.normpath(os.path.join(
            os.path.dirname(__file__),
            "../../../../../../abinbaba/rosenhorn_agent_flow/main_agent/script/atlassian_env.csh"
        ))
        env_file = local_env if os.path.exists(local_env) else fallback_env
        if os.path.exists(env_file):
            try:
                for line in open(env_file):
                    m = re.match(r'^\s*setenv\s+(\w+)\s+["\']?([^"\'\n]+)["\']?', line)
                    if m:
                        k, v = m.group(1), m.group(2).strip()
                        if k == "CONFLUENCE_URL" and not url: url = v
                        elif k == "CONFLUENCE_USERNAME" and not user: user = v
                        elif k == "CONFLUENCE_API_TOKEN" and not token: token = v
            except Exception:
                pass

    if not all([url, user, token]):
        sys.exit("ERROR: Missing Confluence credentials. Set CONFLUENCE_URL, CONFLUENCE_USERNAME, CONFLUENCE_API_TOKEN.")

    return url.rstrip("/"), user, token


def auth_header(user, token):
    cred = base64.b64encode(f"{user}:{token}".encode()).decode()
    return {"Authorization": f"Basic {cred}", "Accept": "application/json", "Content-Type": "application/json"}


# ── API helpers ────────────────────────────────────────────────────────────────

def api_get(url, user, token, path):
    req = urllib.request.Request(f"{url}/rest/api/{path}", headers=auth_header(user, token))
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()}")


def api_put(url, user, token, page_id, payload):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{url}/rest/api/content/{page_id}",
        data=data, method="PUT",
        headers=auth_header(user, token)
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()}")


# ── v2 page helpers (v1 GET/PUT /rest/api/content/{id} now returns HTTP 410) ──

def _v2_request(url, user, token, method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(f"{url}/api/v2/{path}", data=data, method=method,
                                 headers=auth_header(user, token))
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()}")


def get_page(url, user, token, page_id, with_body=True):
    """Return {id, title, version, created_at, body} for a page (storage format)."""
    q = "?body-format=storage" if with_body else ""
    d = _v2_request(url, user, token, "GET", f"pages/{page_id}{q}")
    return {
        "id":         d["id"],
        "title":      d["title"],
        "version":    d["version"]["number"],
        "created_at": d["version"].get("createdAt", ""),
        "body":       d.get("body", {}).get("storage", {}).get("value", ""),
    }


def put_page(url, user, token, page_id, title, body, current_version):
    """Update a page body. Fails with a 409 if the page changed since current_version."""
    payload = {
        "id":      str(page_id),
        "status":  "current",
        "title":   title,
        "body":    {"representation": "storage", "value": body},
        "version": {"number": current_version + 1},
    }
    return _v2_request(url, user, token, "PUT", f"pages/{page_id}", payload)


# ── commands ───────────────────────────────────────────────────────────────────

def cmd_get(page_id, raw=False):
    url, user, token = load_credentials()
    page    = get_page(url, user, token, page_id)
    title   = page["title"]
    version = page["version"]
    body    = page["body"]
    when    = page["created_at"]

    header = (f"Title   : {title}\n"
              f"Version : {version}  (at {when})\n"
              f"Page ID : {page_id}\n")

    if raw:
        # stdout must be the storage body and nothing else, so `get --raw > f`
        # (or a pipe into `put --stdin`) can be edited and pushed back unchanged.
        print(header, file=sys.stderr)
        sys.stdout.write(body)
    else:
        print(header)
        text = re.sub(r"<[^>]+>", " ", body)
        text = re.sub(r"&nbsp;", " ", text)
        text = re.sub(r"&#[0-9]+;", "", text)
        text = re.sub(r" {2,}", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        print(text.strip())


def cmd_ver(page_id):
    url, user, token = load_credentials()
    print(get_page(url, user, token, page_id, with_body=False)["version"])


_GET_HEADER_RE = re.compile(r"\A\s*Title\s*:.*\n\s*Version\s*:.*\n\s*Page ID\s*:\s*\d+")


def cmd_put(page_id, html_body):
    if _GET_HEADER_RE.match(html_body):
        sys.exit("ERROR: body starts with the 'Title / Version / Page ID' header that `get` prints, "
                 "so it would be published as page text. Strip it, or re-fetch with `get --raw` "
                 "(which now writes the body only to stdout).")
    url, user, token = load_credentials()
    page   = get_page(url, user, token, page_id, with_body=False)
    result = put_page(url, user, token, page_id, page["title"], html_body, page["version"])
    print(f"SUCCESS — '{result['title']}' updated to version {result['version']['number']}")


def cmd_find(query):
    url, user, token = load_credentials()
    q = urllib.parse.quote(f'title ~ "{query}" AND type = page')
    data = api_get(url, user, token, f"content/search?cql={q}&limit=10")
    results = data.get("results", [])
    if not results:
        print("No pages found.")
        return
    print(f"{'ID':<15} {'Title'}")
    print("-" * 60)
    for r in results:
        print(f"{r['id']:<15} {r['title']}")


# ── main ───────────────────────────────────────────────────────────────────────

def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(0)

    cmd = args[0].lower()

    if cmd == "get" and len(args) >= 2:
        raw = "--raw" in args
        cmd_get(args[1], raw=raw)

    elif cmd == "ver" and len(args) >= 2:
        cmd_ver(args[1])

    elif cmd == "put" and len(args) >= 2:
        page_id = args[1]
        if "--stdin" in args:
            html_body = sys.stdin.read()
        elif len(args) >= 3:
            with open(args[2]) as f:
                html_body = f.read()
        else:
            sys.exit("ERROR: provide --stdin or a file path")
        cmd_put(page_id, html_body)

    elif cmd == "find" and len(args) >= 2:
        cmd_find(" ".join(args[1:]))

    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
