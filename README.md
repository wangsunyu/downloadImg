# downloadImg

从 tuaow.top 文章页批量下载图片的工具，提供两种下载方式。

---

## 脚本说明

### `download_images_browser.py`（推荐）

使用 Playwright 驱动本地 Chrome 浏览器下载，可正确处理懒加载、分页、登录态等场景。

**特性：**
- 自动读取文章标题，以标题命名保存文件夹
- 支持多页翻页自动采集
- 交互模式：下载完成后可继续输入新链接
- 记录已下载的链接（`.download_history.json`），重复输入时自动提示跳过
- 目标文件夹已存在时提示跳过，避免覆盖

### `download_images.py`

使用 requests + BeautifulSoup 的轻量版本，无需浏览器环境，适合简单页面。

---

## 环境依赖

```bash
pip install playwright requests beautifulsoup4
playwright install chromium
```

> `download_images_browser.py` 依赖本地已安装 Google Chrome，路径为：
> `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`

---

## 启动命令

### 交互模式（推荐）

启动后按提示输入链接，输入 `q` 退出：

```bash
python download_images_browser.py
```

### 直接传入链接

```bash
python download_images_browser.py "https://www.tuaow.top/Articles/Content/xxxx.html"
```

### 指定保存目录

```bash
python download_images_browser.py --output ./images "https://www.tuaow.top/Articles/Content/xxxx.html"
```

### 轻量版（无浏览器）

```bash
python download_images.py "https://www.tuaow.top/Articles/Content/xxxx.html"
python download_images.py "https://www.tuaow.top/Articles/Content/xxxx.html" --output ./images --workers 8
```

---

## 历史记录

下载成功后会自动写入 `.download_history.json`，格式如下：

```json
{
  "https://www.tuaow.top/Articles/Content/2540.html": "/path/to/保存的文件夹"
}
```

再次输入同一链接时会提示已下载并跳过。
