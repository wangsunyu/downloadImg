#!/bin/bash
# 批量将webp图片转换为jpg格式（使用macOS自带的sips工具）

# 使用说明
show_usage() {
    echo "用法: $0 [选项] [目录]"
    echo ""
    echo "选项:"
    echo "  -d, --delete    转换后删除原webp文件"
    echo "  -r, --recursive 递归处理所有子目录"
    echo "  -h, --help      显示此帮助信息"
    echo ""
    echo "示例:"
    echo "  $0                    # 转换当前目录的webp文件"
    echo "  $0 -d                 # 转换并删除原文件"
    echo "  $0 -r                 # 递归转换所有子目录"
    echo "  $0 ./images           # 转换指定目录"
}

# 默认参数
DELETE_ORIGINAL=false
RECURSIVE=false
TARGET_DIR="."

# 解析参数
while [[ $# -gt 0 ]]; do
    case $1 in
        -d|--delete)
            DELETE_ORIGINAL=true
            shift
            ;;
        -r|--recursive)
            RECURSIVE=true
            shift
            ;;
        -h|--help)
            show_usage
            exit 0
            ;;
        *)
            TARGET_DIR="$1"
            shift
            ;;
    esac
done

# 检查目录是否存在
if [ ! -d "$TARGET_DIR" ]; then
    echo "错误：目录不存在: $TARGET_DIR"
    exit 1
fi

# 转换单个目录的函数
convert_directory() {
    local dir="$1"
    local count=0
    local success=0

    echo "处理目录: $dir"

    # 查找所有webp文件
    while IFS= read -r -d '' webp_file; do
        ((count++))
        jpg_file="${webp_file%.webp}.jpg"

        # 转换图片
        if sips -s format jpeg "$webp_file" --out "$jpg_file" > /dev/null 2>&1; then
            ((success++))
            echo "  ✓ $(basename "$webp_file")"

            # 删除原文件（如果指定）
            if [ "$DELETE_ORIGINAL" = true ]; then
                rm "$webp_file"
            fi
        else
            echo "  ✗ 转换失败: $(basename "$webp_file")"
        fi
    done < <(find "$dir" -maxdepth 1 -name "*.webp" -print0)

    if [ $count -eq 0 ]; then
        echo "  未找到webp文件"
    else
        echo "  完成: $success/$count"
    fi

    echo ""
}

# 主逻辑
echo "开始转换 (删除原文件: $DELETE_ORIGINAL)"
echo ""

if [ "$RECURSIVE" = true ]; then
    # 递归处理所有子目录
    find "$TARGET_DIR" -type d ! -path "*/.*" | while read -r dir; do
        convert_directory "$dir"
    done
else
    # 只处理指定目录
    convert_directory "$TARGET_DIR"
fi

echo "全部完成！"
