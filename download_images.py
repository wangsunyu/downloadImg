#!/usr/bin/env python3
"""Download images from tuaow.top article page."""

import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

DEFAULT_URL = "https://www.tuaow.top/Articles/Content/2540.html"
DEFAULT_OUTPUT = "./images"
DEFAULT_WORKERS = 8
BASE_URL = "https://www.tuaow.top"


def fetch_image_urls(page_url: str) -> list[str]:
    """Fetch all lazy-loaded image URLs from the page."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Referer": page_url,
    }
    resp = requests.get(page_url, headers=headers, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    container = soup.find(id="pageContainer")
    if not container:
        raise ValueError("pageContainer not found in page")
    imgs = container.find_all("img", class_="lazyimg")

    urls = []
    for img in imgs:
        # src is already the real URL (not a placeholder) when data-loaded="1"
        src = img.get("src", "").strip()
        if not src or src == "/grey.gif":
            src = img.get("data-original", "").strip()
        if src:
            full_url = BASE_URL + src if src.startswith("/") else src
            urls.append(full_url)

    return urls


def download_one(args: tuple) -> tuple[int, str, bool]:
    """Download a single image. Returns (index, url, success)."""
    idx, url, output_dir, headers = args
    filename = os.path.join(output_dir, f"{idx:03d}.jpg")
    try:
        resp = requests.get(url, headers=headers, timeout=30, stream=True)
        resp.raise_for_status()
        with open(filename, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        return idx, url, True
    except Exception as e:
        print(f"  [FAIL] {idx:03d}: {e}", file=sys.stderr)
        return idx, url, False


def main():
    parser = argparse.ArgumentParser(description="Download images from tuaow.top article page")
    parser.add_argument("url", nargs="?", default=DEFAULT_URL, help="Article page URL")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Output directory")
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS, help="Concurrent workers")
    args = parser.parse_args()

    os.makedirs(args.output, exist_ok=True)

    print(f"Fetching page: {args.url}")
    urls = fetch_image_urls(args.url)
    print(f"Found {len(urls)} images, downloading to '{args.output}' with {args.workers} workers...\n")

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Referer": DEFAULT_URL,
    }
    tasks = [(i + 1, url, args.output, headers) for i, url in enumerate(urls)]

    success, failed = 0, []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(download_one, t): t[0] for t in tasks}
        for future in as_completed(futures):
            idx, url, ok = future.result()
            if ok:
                success += 1
                print(f"  [OK] {idx:03d}/{len(urls)}")
            else:
                failed.append(idx)

    print(f"\nDone: {success}/{len(urls)} downloaded.", end="")
    if failed:
        print(f" Failed: {sorted(failed)}")
    else:
        print()


if __name__ == "__main__":
    main()
