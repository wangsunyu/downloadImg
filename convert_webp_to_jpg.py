#!/usr/bin/env python3
"""批量将webp图片转换为jpg格式"""

import os
import sys
from pathlib import Path
from PIL import Image

def convert_webp_to_jpg(webp_path, quality=95, delete_original=False):
    """转换单个webp文件为jpg"""
    jpg_path = webp_path.with_suffix('.jpg')

    try:
        # 打开webp图片
        img = Image.open(webp_path)

        # 如果是RGBA模式，转换为RGB（jpg不支持透明度）
        if img.mode in ('RGBA', 'LA', 'P'):
            # 创建白色背景
            background = Image.new('RGB', img.size, (255, 255, 255))
            if img.mode == 'P':
                img = img.convert('RGBA')
            background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
            img = background

        # 保存为jpg
        img.save(jpg_path, 'JPEG', quality=quality, optimize=True)

        # 删除原文件（如果指定）
        if delete_original:
            webp_path.unlink()
            return jpg_path, True

        return jpg_path, False
    except Exception as e:
        print(f"  ✗ 转换失败: {e}")
        return None, False

def convert_directory(directory, quality=95, delete_original=False):
    """转换目录中所有webp文件"""
    directory = Path(directory)
    webp_files = list(directory.glob('*.webp'))

    if not webp_files:
        print(f"  未找到webp文件")
        return 0, 0

    total = len(webp_files)
    success = 0

    print(f"  找到 {total} 个webp文件")

    for i, webp_file in enumerate(webp_files, 1):
        print(f"  [{i}/{total}] {webp_file.name}...", end=' ')
        result, deleted = convert_webp_to_jpg(webp_file, quality, delete_original)
        if result:
            success += 1
            if deleted:
                print(f"✓ (已删除原文件)")
            else:
                print(f"✓")

    return success, total


def main():
    import argparse

    parser = argparse.ArgumentParser(description="批量将webp图片转换为jpg格式")
    parser.add_argument('path', nargs='?', default='.', help='要转换的目录路径（默认：当前目录）')
    parser.add_argument('-q', '--quality', type=int, default=95, help='JPG质量 (1-100，默认：95)')
    parser.add_argument('-d', '--delete', action='store_true', help='转换后删除原webp文件')
    parser.add_argument('-r', '--recursive', action='store_true', help='递归处理所有子目录')

    args = parser.parse_args()

    path = Path(args.path)

    if not path.exists():
        print(f"错误：路径不存在: {path}")
        sys.exit(1)

    if path.is_file():
        # 转换单个文件
        print(f"转换文件: {path}")
        result, deleted = convert_webp_to_jpg(path, args.quality, args.delete)
        if result:
            print(f"✓ 转换成功: {result}")
        sys.exit(0)

    # 转换目录
    if args.recursive:
        # 递归处理所有子目录
        directories = [path] + [d for d in path.rglob('*') if d.is_dir() and not d.name.startswith('.')]
    else:
        directories = [path]

    total_success = 0
    total_files = 0

    print(f"开始转换 (质量: {args.quality}, 删除原文件: {args.delete})\n")

    for directory in directories:
        print(f"处理目录: {directory.relative_to(path) if directory != path else '.'}")
        success, total = convert_directory(directory, args.quality, args.delete)
        total_success += success
        total_files += total

    print(f"\n完成！成功转换 {total_success}/{total_files} 个文件")


if __name__ == "__main__":
    main()
