#!/usr/bin/env python3
"""Refresh _data/scholar.json from a Google Scholar profile.

Google Scholar publishes no API and sends no CORS headers, so a visitor's
browser cannot read the citation count directly. This script scrapes the
profile instead, and the result reaches the publications page two ways:

  * Jekyll reads _data/scholar.json at build time (site.data.scholar), so the
    count is in the static HTML. update.sh runs this script before every build.
  * .github/workflows/scholar-citations.yml runs it daily and publishes the
    JSON to the "scholar-data" branch. The page fetches that copy when it
    loads, so the count stays current between deploys.

Run it by hand with:

    python3 bin/fetch_scholar.py

On a CAPTCHA, a network failure, or a markup change it exits non-zero WITHOUT
touching _data/scholar.json, so a blocked run leaves the last good numbers in
place rather than publishing a wrong or empty count.
"""

import datetime
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

USER_ID = os.environ.get("SCHOLAR_USER_ID", "r-Ik__gAAAAJ")
URL = "https://scholar.google.com/citations?user={}&hl=en".format(USER_ID)
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
OUT = pathlib.Path(__file__).resolve().parent.parent / "_data" / "scholar.json"


def parse(html):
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


def main():
    try:
        request = urllib.request.Request(URL, headers={"User-Agent": UA})
        html = urllib.request.urlopen(request, timeout=30).read().decode("utf-8", "replace")
        citations, h_index, i10_index = parse(html)
    except (urllib.error.URLError, ValueError, OSError) as err:
        sys.exit("Could not read Scholar profile ({}); keeping existing data.".format(err))

    data = {
        "citations": citations,
        "citations_display": "{:,}".format(citations),
        "h_index": h_index,
        "i10_index": i10_index,
        # UTC, to the second: the page compares this against the copy baked
        # into the build and keeps whichever is newer.
        "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": URL,
    }
    OUT.write_text(json.dumps(data, indent=2) + "\n")
    print("citations={} h_index={} i10_index={}".format(citations, h_index, i10_index))


if __name__ == "__main__":
    main()
