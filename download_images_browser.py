#!/usr/bin/env python3
"""Download images from tuaow.top using browser automation."""

import argparse
import base64
import json
import os
import re
from playwright.sync_api import sync_playwright

DEFAULT_URL = "https://www.tuaow.top/Articles/Content/2540.html"
DEFAULT_OUTPUT = "."
HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".download_history.json")


def sanitize_dirname(name: str) -> str:
    """Remove characters not safe for directory names."""
    name = re.sub(r'[\\/:*?"<>|]', '', name).strip()
    return name[:100] or "images"


def load_history() -> dict:
    """Load download history from local file."""
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_history(history: dict) -> None:
    """Save download history to local file."""
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


def download(page_url: str, base_output: str = DEFAULT_OUTPUT) -> str:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        )
        page = browser.new_page()

        # Load first page to get title and all page URLs
        print("正在加载页面...")
        page.goto(page_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#pageContainer img.lazyimg", timeout=30000)
        page.wait_for_timeout(3000)

        title = page.evaluate("() => document.querySelector('h1') ? document.querySelector('h1').innerText : document.title")
        folder_name = sanitize_dirname(title)
        output_dir = os.path.join(base_output, folder_name)

        # Check if output directory already exists
        if os.path.exists(output_dir):
            browser.close()
            raise FileExistsError(f"文件夹已存在：{output_dir}")

        os.makedirs(output_dir)
        print(f"标题：{title}")
        print(f"保存至：{output_dir}")

        # Collect all page URLs from pagination
        all_page_urls = page.evaluate("""
            () => {
                const nav = document.querySelector('#pageNav');
                if (!nav) return [];
                return Array.from(nav.querySelectorAll('a[href]'))
                    .map(a => a.href)
                    .filter(h => !h.includes('javascript'));
            }
        """)
        if not all_page_urls:
            all_page_urls = [page_url]
        total_pages = len(all_page_urls)
        print(f"共 {total_pages} 页，开始采集图片...\n")

        all_urls = []

        for pg_idx, pg_url in enumerate(all_page_urls, 1):
            print(f"  第 {pg_idx}/{total_pages} 页...", end=' ', flush=True)
            if pg_idx > 1:
                page.goto(pg_url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#pageContainer img.lazyimg", timeout=30000)

            # Wait for images to stabilize
            stable, last = 0, 0
            while stable < 4:
                page.wait_for_timeout(1000)
                count = page.evaluate("() => document.querySelectorAll('img.lazyimg[data-loaded]').length")
                if count > 0 and count == last:
                    stable += 1
                else:
                    stable, last = 0, count

            imgs = page.evaluate("""
                () => Array.from(document.querySelectorAll('#pageContainer img.lazyimg'))
                    .map(img => img.src || img.getAttribute('data-original') || '')
                    .filter(src => src && !src.includes('/grey.gif'))
            """)
            print(f"{len(imgs)} 张")
            all_urls.extend(imgs)

        total = len(all_urls)
        print(f"\n共 {total} 张图片，开始下载...")

        for i, url in enumerate(all_urls, 1):
            filename = os.path.join(output_dir, f"{i:03d}.jpg")
            img_data = page.evaluate("""
                async (url) => {
                    const resp = await fetch(url, {credentials: 'include'});
                    const buf = await resp.arrayBuffer();
                    const bytes = new Uint8Array(buf);
                    let binary = '';
                    for (let b of bytes) binary += String.fromCharCode(b);
                    return btoa(binary);
                }
            """, url)
            with open(filename, 'wb') as f:
                f.write(base64.b64decode(img_data))
            bar = '█' * (i * 30 // total)
            print(f"\r  [{bar:<30}] {i}/{total}", end='', flush=True)

        print()
        browser.close()
        return output_dir


def main():
    parser = argparse.ArgumentParser(description="Download images using browser, saved to title-named folder")
    parser.add_argument("url", nargs="?", default=None, help="Article page URL")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Base output directory (default: current dir)")
    args = parser.parse_args()

    history = load_history()

    while True:
        if args.url:
            url = args.url.strip()
            args.url = None  # only use once, then prompt
        else:
            try:
                url = input("\n请输入页面链接（输入 q 退出）：").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n已退出。")
                break
        if url.lower() in ("q", "quit", "exit", ""):
            print("已退出。")
            break

        # Check duplicate URL
        if url in history:
            print(f"⚠ 该链接已下载过（保存至：{history[url]}），请输入新的链接。")
            continue

        print(f"\n开始下载：{url}")
        try:
            output_dir = download(url, args.output)
            history[url] = output_dir
            save_history(history)
            print("✓ 下载完成！")
        except FileExistsError as e:
            print(f"⚠ {e}，请输入新的链接。")
        except Exception as e:
            print(f"✗ 下载失败：{e}")


if __name__ == "__main__":
    main()
