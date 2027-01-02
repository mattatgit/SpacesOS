"""Anonymous, one-shot issue reader for personal Home. No repository writes."""

import json
import os
import re
import ssl
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import (
    HTTPRedirectHandler,
    HTTPSHandler,
    ProxyHandler,
    Request,
    build_opener,
)

ENDPOINT = "https://api.github.com/repos/mattatgit/SpacesOS/issues"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def issue(row):
    number, title, comments = row["number"], row["title"], row["comments"]
    if (
        type(number) is not int
        or number < 1
        or type(comments) is not int
        or not isinstance(title, str)
    ):
        raise ValueError("invalid issue")
    return dict(
        number=number,
        title=title,
        comments=comments,
        labels=[
            label["name"]
            for label in row["labels"]
            if isinstance(label.get("name"), str)
        ],
        updated=row["updated_at"],
        created=row["created_at"],
    )


def collect(fetch):
    # Rebuild each request against the fixed public repository. Only the
    # pagination cursor comes from Link, never its host or repository path.
    result = {}
    cursor = None
    for page in range(1, 101):
        query = dict(state="open", per_page=100, page=page)
        if cursor:
            query["after"] = cursor
        rows, link = fetch(ENDPOINT + "?" + urlencode(query))
        if not isinstance(rows, list):
            raise ValueError("invalid page")
        for row in rows:
            if "pull_request" not in row and row["state"] == "open":
                result[row["number"]] = issue(row)
        more = re.search(r'<([^>]+)>;\s*rel="next"', link)
        if not more:
            return list(result.values())
        cursor = parse_qs(urlsplit(more[1]).query).get("after", [None])[0]
    raise ValueError("incomplete feed")


def public_page(url):
    context = ssl.create_default_context(cafile="/etc/ssl/certs/ca-certificates.crt")
    client = build_opener(ProxyHandler({}), NoRedirect(), HTTPSHandler(context=context))
    request = Request(
        url,
        headers={
            "User-Agent": "SpacesOS-Up-Next",
            "Accept": "application/vnd.github+json",
        },
    )
    with client.open(request, timeout=10) as response:
        return json.loads(response.read(8 * 1024 * 1024)), response.headers.get(
            "Link", ""
        )


def write_cache(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(json.dumps(data).encode())
    os.replace(temp.name, path)


def update(path, fetch, emit):
    # Deliver the previous complete snapshot before starting any network I/O.
    try:
        saved = json.loads(path.read_text())
        if isinstance(saved, list) and all(
            type(x["number"]) is int
            and isinstance(x["title"], str)
            and type(x["comments"]) is int
            and isinstance(x["labels"], list)
            and isinstance(x["updated"], str)
            and isinstance(x["created"], str)
            for x in saved
        ):
            emit(dict(state="cached", issues=saved))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        issues = collect(fetch)
    except HTTPError as error:
        if error.code in (403, 429):
            try:
                retry = max(
                    int(error.headers.get("Retry-After", 0)),
                    int(error.headers.get("X-RateLimit-Reset", 0)) - int(time.time()),
                )
            except ValueError:
                retry = 0
            emit(dict(state="limited", retry=max(300, retry)))
        else:
            emit(dict(state="offline"))
        return
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        emit(dict(state="offline"))
        return
    try:
        write_cache(path, issues)
    except OSError:
        pass  # A read-only cache must not prevent online use.
    emit(dict(state="ready", issues=issues))


if __name__ == "__main__":
    cache = (
        Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache")
        / "SpacesOS/up-next-v1.json"
    )
    update(cache, public_page, lambda reply: print(json.dumps(reply), flush=True))
