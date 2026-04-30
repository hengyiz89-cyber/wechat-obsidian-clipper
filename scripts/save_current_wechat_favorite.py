#!/usr/bin/env python3
"""Save a copied/current WeChat favorite into the Obsidian WorkBuddy inbox."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


DEFAULT_VAULT = Path("/Users/zhanghengyi/My Ai+/知识库")
DEFAULT_NOTE_DIR = DEFAULT_VAULT / "01-Inbox/待处理/微信收藏"
DEFAULT_ATTACH_DIR = DEFAULT_VAULT / "40-附件资产/images/wechat-clipper"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
)


class ClipError(RuntimeError):
    pass


def run(cmd: list[str], *, input_text: str | None = None, timeout: int = 10) -> str:
    try:
        proc = subprocess.run(
            cmd,
            input=input_text,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ClipError(str(exc)) from exc
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or "command failed"
        raise ClipError(detail)
    return proc.stdout


def get_clipboard(prefer: str = "txt") -> str:
    # Prefer native Cocoa API (more reliable than pbpaste from .app bundles).
    try:
        import AppKit  # pyobjc-framework-Cocoa

        pb = AppKit.NSPasteboard.generalPasteboard()
        type_key = (
            AppKit.NSPasteboardTypeString
            if prefer == "txt"
            else AppKit.NSPasteboardTypeHTML
        )
        obj = pb.stringForType_(type_key)
        if obj is not None:
            return str(obj)
    except Exception:
        pass
    # Fallback: pbpaste shell command.
    args = ["pbpaste"]
    if prefer in {"txt", "html", "rtf"}:
        args.extend(["-Prefer", prefer])
    try:
        return run(args)
    except ClipError:
        return ""


def set_clipboard(text: str) -> None:
    try:
        run(["pbcopy"], input_text=text)
    except ClipError:
        pass


def copy_from_wechat(preserve_clipboard: bool = True) -> str:
    previous = get_clipboard("txt")
    try:
        run(["open", "-a", "WeChat"], timeout=15)
    except ClipError:
        try:
            run(["open", "/Applications/WeChat.app"], timeout=15)
        except ClipError:
            # In restricted shells, LaunchServices may be unavailable. Continue
            # so the user can make WeChat frontmost manually before running.
            pass
    time.sleep(0.3)
    script = """
tell application "System Events"
  keystroke "c" using command down
end tell
delay 0.5
"""
    run(["osascript", "-e", script], timeout=15)
    copied_parts = [get_clipboard("html"), get_clipboard("txt")]
    if preserve_clipboard:
        set_clipboard(previous)
    return "\n".join(part for part in copied_parts if part)


def extract_urls(text: str) -> list[str]:
    if not text:
        return []
    text = html.unescape(text)
    hrefs = re.findall(r'href=["\']([^"\']+)["\']', text, flags=re.I)
    plain = re.findall(r"https?://[^\s<>'\"，。；、)）]+", text)
    urls: list[str] = []
    for raw in hrefs + plain:
        url = html.unescape(raw).strip()
        if url and url not in urls:
            urls.append(url)
    urls.sort(key=lambda u: (0 if "mp.weixin.qq.com" in u else 1, len(u)))
    return urls


def choose_url(args: argparse.Namespace) -> tuple[str, str]:
    if args.url:
        return args.url.strip(), "argument"

    material = ""
    source = "clipboard"
    if args.copy_from_wechat:
        material = copy_from_wechat(preserve_clipboard=not args.keep_clipboard)
        source = "wechat-copy"
    elif args.from_clipboard:
        material = "\n".join([get_clipboard("html"), get_clipboard("txt")])
    else:
        material = "\n".join([get_clipboard("html"), get_clipboard("txt")])

    urls = extract_urls(material)
    if not urls:
        raise ClipError("没有从当前微信内容或剪贴板中找到可用链接。")
    return urls[0], source


def fetch_url(url: str) -> tuple[str, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
            final_url = resp.geturl()
            charset = resp.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as exc:
        raise ClipError(f"网页访问失败：HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise ClipError(f"网页访问失败：{exc.reason}") from exc
    return data.decode(charset, errors="replace"), final_url


def first_match(patterns: list[str], text: str) -> str:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.I | re.S)
        if match:
            return clean_text(match.group(1))
    return ""


def clean_text(value: str) -> str:
    value = html.unescape(value or "")
    value = re.sub(r"<[^>]+>", "", value)
    value = value.replace("\\x26", "&").replace("\\/", "/")
    value = value.replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", value).strip()


def parse_js_string(name: str, text: str) -> str:
    # Match var name = 'string' or var name = "string"
    # No trailing \s*; because WeChat may chain .html(false) after the string.
    # Do NOT use re.S: JS strings don't span lines and .*? would over-match.
    pattern = rf"var\s+{re.escape(name)}\s*=\s*(['\"])(.*?)\1"
    match = re.search(pattern, text, flags=re.I)
    if not match:
        return ""
    raw = match.group(2)
    if "\\" not in raw:
        return clean_text(raw)
    try:
        return clean_text(bytes(raw, "utf-8").decode("unicode_escape"))
    except UnicodeDecodeError:
        return clean_text(raw)


def parse_article_metadata(page: str, url: str) -> dict[str, str]:
    title = (
        # Prefer meta tags and DOM elements — they are always clean.
        first_match(
            [
                r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:title["\']',
                r'<h1[^>]+id=["\']activity-name["\'][^>]*>(.*?)</h1>',
                r"<title[^>]*>(.*?)</title>",
            ],
            page,
        )
        # Fallback to JS variable (may have .html() chaining in modern WeChat).
        or parse_js_string("msg_title", page)
    )
    author = (
        first_match(
            [
                r'<meta[^>]+name=["\']author["\'][^>]+content=["\']([^"\']+)["\']',
                r'<span[^>]+id=["\']js_name["\'][^>]*>(.*?)</span>',
            ],
            page,
        )
        or parse_js_string("profile_nickname", page)
    )
    description = (
        parse_js_string("msg_desc", page)
        or first_match(
            [
                r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)["\']',
                r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']*)["\']',
            ],
            page,
        )
    )
    published_at = ""
    ct_match = re.search(r"var\s+ct\s*=\s*['\"]?(\d{9,13})['\"]?", page)
    if ct_match:
        timestamp = int(ct_match.group(1))
        if timestamp > 10_000_000_000:
            timestamp //= 1000
        published_at = dt.datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
    if not published_at:
        published_at = first_match(
            [r'<em[^>]+id=["\']publish_time["\'][^>]*>(.*?)</em>'],
            page,
        )
    return {
        "title": title or "未命名微信收藏",
        "author": author,
        "description": description,
        "published_at": published_at,
        "source_url": url,
    }


def find_js_content(page: str) -> str:
    match = re.search(r"<div\b[^>]*id=[\"']js_content[\"'][^>]*>", page, flags=re.I)
    if not match:
        return ""
    pos = match.end()
    depth = 1
    for tag in re.finditer(r"<(/?)([a-zA-Z0-9]+)\b[^>]*>", page[pos:], flags=re.I):
        name = tag.group(2).lower()
        if name != "div":
            continue
        if tag.group(1):
            depth -= 1
            if depth == 0:
                return page[pos : pos + tag.start()]
        else:
            depth += 1
    return page[pos:]


def absolute_url(url: str, base_url: str) -> str:
    if not url:
        return ""
    url = html.unescape(url.strip())
    if url.startswith("//"):
        return "https:" + url
    return urllib.parse.urljoin(base_url, url)


def extension_from_url_or_type(url: str, content_type: str) -> str:
    path_ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
    if path_ext in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}:
        return path_ext
    if "png" in content_type:
        return ".png"
    if "gif" in content_type:
        return ".gif"
    if "webp" in content_type:
        return ".webp"
    return ".jpg"


def download_image(url: str, attach_dir: Path, dry_run: bool) -> Path | None:
    if not url:
        return None
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Referer": "https://mp.weixin.qq.com/"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
            content_type = resp.headers.get("content-type", "")
    except Exception:
        return None
    ext = extension_from_url_or_type(url, content_type)
    target = attach_dir / f"wechat-{digest}{ext}"
    if not dry_run:
        attach_dir.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(data)
    return target


def replace_images(content_html: str, base_url: str, note_dir: Path, attach_dir: Path, dry_run: bool) -> str:
    def repl(match: re.Match[str]) -> str:
        tag = match.group(0)
        src = first_match(
            [
                r'\bdata-src=["\']([^"\']+)["\']',
                r'\bsrc=["\']([^"\']+)["\']',
            ],
            tag,
        )
        alt = first_match([r'\balt=["\']([^"\']*)["\']'], tag) or "image"
        url = absolute_url(src, base_url)
        local = download_image(url, attach_dir, dry_run)
        if local:
            rel = os.path.relpath(local, note_dir).replace(os.sep, "/")
            return f"\n\n![{alt}]({rel})\n\n"
        if url:
            return f"\n\n![{alt}]({url})\n\n"
        return ""

    return re.sub(r"<img\b[^>]*>", repl, content_html, flags=re.I)


def html_to_markdown(content_html: str, base_url: str, note_dir: Path, attach_dir: Path, dry_run: bool) -> str:
    text = replace_images(content_html, base_url, note_dir, attach_dir, dry_run)
    text = re.sub(r"(?is)<(script|style|svg|noscript)\b.*?</\1>", "", text)
    for level in range(1, 7):
        text = re.sub(
            rf"(?is)<h{level}\b[^>]*>(.*?)</h{level}>",
            lambda m, n=level: "\n\n" + ("#" * n) + " " + clean_text(m.group(1)) + "\n\n",
            text,
        )
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?is)</p\s*>", "\n\n", text)
    text = re.sub(r"(?is)</div\s*>", "\n\n", text)
    text = re.sub(r"(?is)</section\s*>", "\n\n", text)
    text = re.sub(r"(?is)<li\b[^>]*>", "- ", text)
    text = re.sub(r"(?is)</li\s*>", "\n", text)
    text = re.sub(
        r"(?is)<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>",
        lambda m: f"[{clean_text(m.group(2)) or clean_text(m.group(1))}]({absolute_url(m.group(1), base_url)})",
        text,
    )
    text = re.sub(r"(?is)<[^>]+>", "", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def classify_content_type(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    host = parsed.netloc.lower()
    if "mp.weixin.qq.com" in host:
        return "wechat-official-account"
    if "channels.weixin.qq.com" in host or "finder" in parsed.path.lower():
        return "wechat-video"
    if "servicewechat.com" in host or re.search(r"/wx[a-f0-9]{16,}", parsed.path, flags=re.I):
        return "wechat-mini-program"
    return "wechat-link"


def yaml_quote(value: str) -> str:
    value = (value or "").replace("\\", "\\\\").replace('"', '\\"')
    return f'"{value}"'


def safe_filename(title: str) -> str:
    name = re.sub(r"[\\/:*?\"<>|#\[\]\n\r\t]", " ", title)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name[:90] or "未命名微信收藏"


def unique_note_path(note_dir: Path, title: str, url: str) -> Path:
    date_prefix = dt.datetime.now().strftime("%Y-%m-%d")
    base = f"{date_prefix} - {safe_filename(title)}"
    candidate = note_dir / f"{base}.md"
    if not candidate.exists():
        return candidate
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    candidate = note_dir / f"{base} - {digest}.md"
    counter = 2
    while candidate.exists():
        candidate = note_dir / f"{base} - {digest}-{counter}.md"
        counter += 1
    return candidate


def build_frontmatter(meta: dict[str, str], content_type: str) -> str:
    fields = [
        "---",
        "status: 待处理",
        "source: wechat-favorite",
        f"source_url: {yaml_quote(meta.get('source_url', ''))}",
        f"content_type: {content_type}",
        f"title: {yaml_quote(meta.get('title', '未命名微信收藏'))}",
        f"author: {yaml_quote(meta.get('author', ''))}",
        f"published_at: {yaml_quote(meta.get('published_at', ''))}",
        f"clipped_at: {yaml_quote(dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))}",
        "workbuddy_inbox: true",
        'workbuddy_next_action: "triage"',
        'workbuddy_suggested_domains: ["AI学习", "国际物流", "国内物流", "兴趣"]',
        "tags: [微信收藏, 待处理, 网页剪藏]",
        "---",
        "",
    ]
    return "\n".join(fields)


def processing_block() -> str:
    return """## 处理建议

- [ ] 判断归档方向：AI学习 / 国际物流 / 国内物流 / 兴趣
- [ ] 提炼摘要、关键词和可复用要点
- [ ] 判断是否需要移动到 `10-原始资料/` 或沉淀到 `20-Wiki/`
- [ ] 如涉及客户、报价、合同、联系人、订单号或供应商成本，先脱敏再进入公开 Wiki
"""


def build_article_note(meta: dict[str, str], body: str, content_type: str) -> str:
    title = meta.get("title") or "未命名微信收藏"
    parts = [
        build_frontmatter(meta, content_type),
        f"# {title}",
        "",
    ]
    if meta.get("description"):
        parts.extend([f"> {meta['description']}", ""])
    parts.extend(
        [
            f"- 来源：{meta.get('source_url', '')}",
            f"- 作者：{meta.get('author', '') or '未知'}",
            f"- 发布时间：{meta.get('published_at', '') or '未知'}",
            "",
            processing_block(),
            "",
            "## 原文",
            "",
            body or "（未能提取正文，保留来源链接供后续处理。）",
            "",
        ]
    )
    return "\n".join(parts).rstrip() + "\n"


def build_index_note(meta: dict[str, str], content_type: str, reason: str) -> str:
    title = meta.get("title") or "未命名微信收藏"
    body = [
        build_frontmatter(meta, content_type),
        f"# {title}",
        "",
        "## 捕获结果",
        "",
        f"- 内容类型：{content_type}",
        f"- 来源链接：{meta.get('source_url', '')}",
        f"- 未保存完整正文原因：{reason}",
        "",
        processing_block(),
        "",
        "## 原始线索",
        "",
        meta.get("description", "") or "（暂无更多可用元数据。）",
        "",
    ]
    return "\n".join(body).rstrip() + "\n"


def save_note(note_dir: Path, title: str, url: str, content: str, dry_run: bool) -> Path:
    note_path = unique_note_path(note_dir, title, url)
    if not dry_run:
        note_dir.mkdir(parents=True, exist_ok=True)
        note_path.write_text(content, encoding="utf-8")
    return note_path


def clip(args: argparse.Namespace) -> Path:
    note_dir = Path(args.note_dir).expanduser()
    attach_dir = Path(args.attach_dir).expanduser()
    url, source = choose_url(args)
    content_type = classify_content_type(url)
    meta = {"title": "未命名微信收藏", "source_url": url, "author": "", "published_at": "", "description": ""}

    if content_type != "wechat-official-account":
        note = build_index_note(meta, content_type, "该链接不是公众号文章，第一版仅生成待处理索引。")
        return save_note(note_dir, meta["title"], url, note, args.dry_run)

    try:
        page, final_url = fetch_url(url)
        meta = parse_article_metadata(page, final_url)
        content_html = find_js_content(page)
        if not content_html:
            note = build_index_note(meta, content_type, "未找到公众号正文节点 js_content。")
        else:
            body = html_to_markdown(content_html, final_url, note_dir, attach_dir, args.dry_run)
            note = build_article_note(meta, body, content_type)
    except ClipError as exc:
        meta["description"] = f"捕获入口：{source}"
        note = build_index_note(meta, content_type, str(exc))
    return save_note(note_dir, meta.get("title") or "未命名微信收藏", url, note, args.dry_run)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Save a WeChat favorite/link into Obsidian WorkBuddy inbox.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--url", help="WeChat article/link URL to clip.")
    source.add_argument("--from-clipboard", action="store_true", help="Extract the URL from the current clipboard.")
    source.add_argument("--copy-from-wechat", action="store_true", help="Activate WeChat and press Command-C, then clip the copied URL.")
    parser.add_argument("--keep-clipboard", action="store_true", help="When using --copy-from-wechat, leave the copied WeChat content on the clipboard.")
    parser.add_argument("--note-dir", default=str(DEFAULT_NOTE_DIR), help="Obsidian folder for generated notes.")
    parser.add_argument("--attach-dir", default=str(DEFAULT_ATTACH_DIR), help="Obsidian folder for downloaded images.")
    parser.add_argument("--dry-run", action="store_true", help="Resolve and render without writing files.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    try:
        path = clip(args)
    except ClipError as exc:
        print(f"失败：{exc}", file=sys.stderr)
        return 1
    if args.dry_run:
        print(f"演练完成，将写入：{path}")
    else:
        print(f"已保存：{path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
