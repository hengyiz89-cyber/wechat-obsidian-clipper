---
name: wechat-obsidian-clipper
description: >-
  Save the currently selected or opened Mac WeChat favorite, WeChat official
  account article, WeChat video, mini-program card, or copied WeChat link into
  the user's Obsidian WorkBuddy inbox. Use when the user says 保存当前微信收藏到
  Obsidian, 剪藏这篇微信文章, 把微信收藏放进待处理, 微信收藏剪藏, or asks to capture
  WeChat content for later WorkBuddy processing.
metadata:
  short-description: Save WeChat favorites to Obsidian inbox
---

# WeChat Obsidian Clipper

Use this skill to save a Mac WeChat favorite or copied WeChat link into the
Obsidian vault's WorkBuddy intake folder.

## Default Paths

- Vault: `/Users/zhanghengyi/My Ai+/知识库`
- Notes: `/Users/zhanghengyi/My Ai+/知识库/01-Inbox/待处理/微信收藏/`
- Attachments: `/Users/zhanghengyi/My Ai+/知识库/40-附件资产/images/wechat-clipper/`

Do not save clipped WeChat material directly into `10-原始资料/` or `20-Wiki/`
unless the user explicitly asks. The default is inbox-first so WorkBuddy can
later triage, summarize, and move the note.

## Workflow

**Note**: `--copy-from-wechat` (auto-activate WeChat + simulate Cmd+C) does NOT
work reliably — WeChat Favorites does not respond to Cmd+C, and sandboxed
System Events may lack accessibility permissions. The recommended workflow is
`--from-clipboard`.

### Primary workflow: user copies link manually

1. Ask the user to right-click the desired item in Mac WeChat Favorites and
   choose **Copy Link** (only one step for the user).

2. When the user confirms the link is copied, run:

   ```bash
   python3 /Users/zhanghengyi/My\ Ai+/SKILLS及工具/wechat-obsidian-clipper/scripts/save_current_wechat_favorite.py --from-clipboard
   ```

### Alternative: user provides URL directly

If the user shares a WeChat URL in the conversation, run:

   ```bash
   python3 /Users/zhanghengyi/My\ Ai+/SKILLS及工具/wechat-obsidian-clipper/scripts/save_current_wechat_favorite.py --url 'https://mp.weixin.qq.com/...'
   ```

### Legacy (unreliable): auto-copy from WeChat

This mode attempts to activate WeChat and simulate Cmd+C. It requires macOS
Accessibility permissions and may fail silently.

   ```bash
   python3 /Users/zhanghengyi/My\ Ai+/SKILLS及工具/wechat-obsidian-clipper/scripts/save_current_wechat_favorite.py --copy-from-wechat
   ```

## Behavior

- WeChat official account articles (`mp.weixin.qq.com`) are saved with title,
  author, publication time, source URL, article body, images, and clip time.
- Video, mini-program, and unsupported links are saved as inbox index notes
  with available metadata, URL, content type, and the reason full text was not
  captured.
- Every note includes WorkBuddy-friendly frontmatter:
  `status: 待处理`, `source: wechat-favorite`, `source_url`, `content_type`,
  `clipped_at`, and `tags: [微信收藏, 待处理, 网页剪藏]`.
- Every note includes a `处理建议` checklist so WorkBuddy can later decide
  whether it belongs in `AI学习`, `国际物流`, `国内物流`, or `兴趣`.

## Guardrails

- Do not read, decrypt, or modify WeChat databases.
- Do not bulk-sync favorites in this version.
- Preserve user privacy: sensitive client, quote, contract, order, contact, or
  supplier-cost information remains in `01-Inbox/待处理` until the user or
  WorkBuddy explicitly processes it.
- If full-text capture fails, still create a useful inbox index note instead of
  stopping with only an error.
