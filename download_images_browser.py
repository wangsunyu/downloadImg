#!/usr/bin/env python3
"""使用浏览器自动化从 tuaow.top 下载图片。"""

import argparse
import base64
import json
import os
import platform
import re
from playwright.sync_api import sync_playwright

DEFAULT_URL = "https://www.tuaow.top/Articles/Content/2540.html"
DEFAULT_OUTPUT = "."
HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".download_history.json")

AUTO_SUCCESS_TARGET = 10
AUTO_MAX_CONSECUTIVE_FAILURES = 5


def _get_chrome_path():
    """根据操作系统返回 Chrome 路径，如果找不到返回 None。
    优先从环境变量 CHROME_PATH 读取。"""
    # 优先从环境变量读取
    env_path = os.environ.get("CHROME_PATH")
    if env_path and os.path.exists(env_path):
        return env_path

    system = platform.system()

    if system == "Darwin":  # macOS
        path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        return path if os.path.exists(path) else None

    elif system == "Windows":
        # 尝试常见路径
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")

        possible_paths = [
            os.path.join(program_files, "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(program_files_x86, "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "Application", "chrome.exe"),
        ]

        for path in possible_paths:
            if os.path.exists(path):
                return path
        return None

    else:  # Linux 或其他
        # 尝试常见路径
        possible_paths = [
            "/usr/bin/google-chrome",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
        ]
        for path in possible_paths:
            if os.path.exists(path):
                return path
        return None


def _launch_browser():
    """启动 Playwright 浏览器，返回 (pw, browser)"""
    pw = sync_playwright().start()

    launch_options = {"headless": True}
    chrome_path = _get_chrome_path()

    # 只有找到有效路径才使用，否则让 Playwright 自动查找
    if chrome_path:
        launch_options["executable_path"] = chrome_path

    browser = pw.chromium.launch(**launch_options)
    return pw, browser


def extract_url_number(url):
    """从 URL 中提取编号，返回 (number, prefix, suffix) 或 None"""
    m = re.search(r'^(.*/)(\d+)(\.html.*)$', url)
    if m:
        return int(m.group(2)), m.group(1), m.group(3)
    return None


def sanitize_dirname(name: str) -> str:
    """移除不适合用作目录名的字符。"""
    name = re.sub(r'[\\/:*?"<>|]', '', name).strip()
    return name[:100] or "images"


def load_history() -> dict:
    """从本地文件加载下载历史记录。"""
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_history(history: dict) -> None:
    """将下载历史记录保存到本地文件。"""
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


def download(page_url: str, base_output: str = DEFAULT_OUTPUT, browser=None) -> str:
    pw = None
    own_browser = browser is None
    if own_browser:
        pw, browser = _launch_browser()

    page = browser.new_page()

    try:
        # 加载首页，获取标题和所有分页链接
        print("正在加载页面...")
        page.goto(page_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#pageContainer img.lazyimg", timeout=30000)
        page.wait_for_timeout(3000)

        title = page.evaluate("() => { const h = document.querySelector('h1'); return h ? h.innerText : document.title; }")
        folder_name = sanitize_dirname(title)
        output_dir = os.path.join(base_output, folder_name)

        try:
            os.makedirs(output_dir, exist_ok=False)
        except FileExistsError:
            raise FileExistsError(f"文件夹已存在：{output_dir}")
        print(f"标题：{title}")
        print(f"保存至：{output_dir}")

        # 收集分页中的所有页面链接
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

            # 等待图片加载稳定（最多 30 秒）
            stable, last, elapsed = 0, 0, 0
            while stable < 4 and elapsed < 30:
                page.wait_for_timeout(1000)
                elapsed += 1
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
                    const chunk = 8192;
                    for (let i = 0; i < bytes.length; i += chunk) {
                        binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
                    }
                    return btoa(binary);
                }
            """, url)
            with open(filename, 'wb') as f:
                f.write(base64.b64decode(img_data))
            bar = '█' * (i * 30 // total)
            print(f"\r  [{bar:<30}] {i}/{total}", end='', flush=True)

        print()
        return output_dir
    finally:
        page.close()
        if own_browser and pw:
            browser.close()
            pw.stop()


def auto_download(start_url: str, base_output: str = DEFAULT_OUTPUT):
    """从 start_url 开始自动递增编号下载，成功 10 个后停止。"""
    parsed = extract_url_number(start_url)
    if not parsed:
        print("✗ 无法从 URL 中提取编号，无法使用自动模式。")
        return

    number, prefix, suffix = parsed
    history = load_history()
    success_count = 0
    consecutive_failures = 0

    pw, browser = _launch_browser()

    try:
        while success_count < AUTO_SUCCESS_TARGET:
            url = f"{prefix}{number}{suffix}"
            print(f"\n[自动模式 {success_count}/{AUTO_SUCCESS_TARGET}] 编号 {number}: {url}")

            if url in history:
                print("  ⚠ 已下载过，跳过。")
                number += 1
                continue

            try:
                output_dir = download(url, base_output, browser=browser)
                history[url] = output_dir
                save_history(history)
                success_count += 1
                consecutive_failures = 0
                print(f"  ✓ 下载完成！({success_count}/{AUTO_SUCCESS_TARGET})")
            except FileExistsError as e:
                print(f"  ⚠ {e}，跳过。")
            except Exception as e:
                print(f"  ✗ 下载失败：{e}")
                consecutive_failures += 1
                if consecutive_failures >= AUTO_MAX_CONSECUTIVE_FAILURES:
                    print(f"\n连续失败 {AUTO_MAX_CONSECUTIVE_FAILURES} 次，停止自动下载。")
                    break

            number += 1
    finally:
        browser.close()
        pw.stop()

    print(f"\n自动下载结束，共成功 {success_count} 个。")


def main():
    parser = argparse.ArgumentParser(description="使用浏览器下载图片，保存到以标题命名的文件夹")
    parser.add_argument("url", nargs="?", default=None, help="文章页面链接")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="输出根目录（默认：当前目录）")
    parser.add_argument("--auto", action="store_true", help="自动递增编号下载模式")
    args = parser.parse_args()

    # CLI 直接自动模式
    if args.auto and args.url:
        auto_download(args.url, args.output)
        return

    history = load_history()
    auto_mode = args.auto

    while True:
        mode_hint = " [自动模式已开启]" if auto_mode else ""
        if args.url:
            url = args.url.strip()
            args.url = None
        else:
            try:
                url = input(f"\n{mode_hint}请输入页面链接（输入 q 退出，输入 auto 切换自动模式）：").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n已退出。")
                break
        if url.lower() in ("q", "quit", "exit", ""):
            print("已退出。")
            break
        if url.lower() == "auto":
            auto_mode = not auto_mode
            print(f"自动模式已{'开启' if auto_mode else '关闭'}。")
            continue

        if auto_mode:
            auto_download(url, args.output)
            history = load_history()  # reload after auto_download updates it
            continue

        # 普通单次下载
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
