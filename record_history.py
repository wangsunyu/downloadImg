#!/usr/bin/env python3
"""记录当前已下载的文件夹到历史记录中"""

import json
import os

HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".download_history.json")

def main():
    # 加载现有历史记录
    history = {}
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            history = json.load(f)
        print(f"已加载现有历史记录，共 {len(history)} 条")
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    # 获取当前目录下所有文件夹
    folders = []
    for item in os.listdir("."):
        if os.path.isdir(item) and not item.startswith(".") and item != "images":
            folders.append(item)

    print(f"\n发现 {len(folders)} 个已下载的文件夹")

    # Pre-build a set of known paths for O(1) lookups
    known_paths = set()
    for path in history.values():
        known_paths.add(os.path.abspath(path))
        known_paths.add(path)

    # 记录到历史中（使用文件夹路径作为key和value）
    added = 0
    for folder in folders:
        folder_path = os.path.abspath(folder)
        if folder_path not in known_paths and folder not in known_paths:
            # 使用特殊标记作为key，表示这是手动添加的历史记录
            key = f"[ARCHIVED:{folder}]"
            history[key] = folder
            known_paths.add(folder_path)
            known_paths.add(folder)
            added += 1
            print(f"  ✓ {folder}")

    # 保存历史记录
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

    print(f"\n完成！新增 {added} 条记录，总计 {len(history)} 条")
    print(f"历史记录已保存到：{HISTORY_FILE}")


if __name__ == "__main__":
    main()
