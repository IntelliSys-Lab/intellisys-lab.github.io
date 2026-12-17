#!/usr/bin/env python3
"""Refresh _data/scholar.json with the lab's Google Scholar metrics.

Google Scholar publishes no API and sends no CORS headers, so a visitor's
browser cannot read the citation count directly. This script fetches it
instead, and the result reaches the publications page two ways:

  * Jekyll reads _data/scholar.json at build time (site.data.scholar), so the
    count is in the static HTML. update.sh runs this script before every build.
  * .github/workflows/scholar-citations.yml runs it daily and publishes the
    JSON to the "scholar-data" branch. The page fetches that copy when it
    loads, so the count stays current between deploys.

Sources, tried in order:

  1. SerpAPI's Google Scholar Author API, when SERPAPI_KEY is set. This is what
     the daily workflow uses: Scholar answers GitHub's runners with HTTP 403.
     The free plan's 250 searches a month cover a daily run.
  2. Scraping the Scholar profile page directly. This works from an ordinary
     home or campus connection, which is how update.sh runs it.

Run it by hand with:

    python3 bin/fetch_scholar.py                  # scrape Scholar directly
    SERPAPI_KEY=... python3 bin/fetch_scholar.py  # SerpAPI, then direct

If every source fails (blocked, network down, markup or API change) it exits
non-zero WITHOUT touching _data/scholar.json, so a failed run leaves the last
good numbers in place rather than publishing a wrong or empty count.
"""

import datetime
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

USER_ID = os.environ.get("SCHOLAR_USER_ID", "r-Ik__gAAAAJ")
PROFILE_URL = "https://scholar.google.com/citations?user={}&hl=en".format(USER_ID)
SERPAPI_URL = "https://serpapi.com/search.json"
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
OUT = pathlib.Path(__file__).resolve().parent.parent / "_data" / "scholar.json"


def get(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", "replace")


def parse_serpapi(payload):
    """Pull (citations, h-index, i10-index) out of a SerpAPI author response.

    The metrics arrive as cited_by.table, a list of one-key objects such as
    {"citations": {"all": 5895, "since_2021": 4100}}; we keep the all-time
    values. The citation count is required. SerpAPI's documentation shows only
    the citations row, so the h-index and i10-index are optional (None when
    absent).
    """
    data = json.loads(payload)
    if data.get("error"):
        raise ValueError("SerpAPI error: {}".format(data["error"]))

    metrics = {}
    for row in (data.get("cited_by") or {}).get("table") or []:
        for name, values in row.items():
            if isinstance(values, dict) and isinstance(values.get("all"), int):
                metrics[name] = values["all"]

    citations = metrics.get("citations")
    if not citations or citations <= 0:
        raise ValueError("SerpAPI response has no citation count")
    return citations, metrics.get("h_index"), metrics.get("i10_index")


def parse_profile(html):
    """Pull (citations, h-index, i10-index) out of the profile's metrics table.

    The table renders two columns per row -- all-time and recent -- so the six
    cells arrive as [cites_all, cites_recent, h_all, h_recent, i10_all,
    i10_recent] and we keep the all-time ones.
    """
    if "gs_captcha" in html or "unusual traffic" in html:
        raise ValueError("Google Scholar served a CAPTCHA")

    cells = [int(n) for n in re.findall(r'class="gsc_rsb_std">(\d+)</td>', html)]
    if len(cells) < 6:
        raise ValueError(
            "unexpected markup: found {} metric cells, expected 6".format(len(cells))
        )

    citations, h_index, i10_index = cells[0], cells[2], cells[4]
    if citations <= 0:
        raise ValueError("parsed a citation count of 0")
    return citations, h_index, i10_index


def from_serpapi(key):
    query = urllib.parse.urlencode({
        "engine": "google_scholar_author",
        "author_id": USER_ID,
        "hl": "en",
        "api_key": key,
    })
    try:
        payload = get("{}?{}".format(SERPAPI_URL, query))
    except urllib.error.HTTPError as err:
        # SerpAPI explains failures (bad key, quota used up) in a JSON body.
        payload = err.read().decode("utf-8", "replace")
        try:
            message = json.loads(payload).get("error")
        except ValueError:
            message = None
        raise ValueError("HTTP {}{}".format(err.code, ": " + message if message else ""))
    return parse_serpapi(payload)


def from_profile():
    return parse_profile(get(PROFILE_URL, {"User-Agent": UA}))


def main():
    sources = []
    key = os.environ.get("SERPAPI_KEY", "").strip()
    if key:
        sources.append(("serpapi", lambda: from_serpapi(key)))
    sources.append(("scholar", from_profile))

    failures = []
    for name, fetch in sources:
        try:
            citations, h_index, i10_index = fetch()
            break
        except (urllib.error.URLError, ValueError, OSError) as err:
            # The messages above never contain the request URL, so the API
            # key cannot leak into logs through them.
            failures.append("{}: {}".format(name, err))
            print("{} failed ({})".format(name, err), file=sys.stderr)
    else:
        sys.exit("Could not read citation metrics ({}); keeping existing data.".format(
            "; ".join(failures)))

    data = {
        "citations": citations,
        "citations_display": "{:,}".format(citations),
    }
    if h_index is not None:
        data["h_index"] = h_index
    if i10_index is not None:
        data["i10_index"] = i10_index
    data.update({
        # UTC, to the second: the page compares this against the copy baked
        # into the build and keeps whichever is newer.
        "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "via": name,
        "source": PROFILE_URL,
    })
    OUT.write_text(json.dumps(data, indent=2) + "\n")
    print("citations={} h_index={} i10_index={} via={}".format(citations, h_index, i10_index, name))


if __name__ == "__main__":
    main()
