# 微信剪藏 → Obsidian 🧵📓

> 一个不太会写代码的人做的小工具，把微信收藏的文章一键存到 Obsidian。

## 我是谁

我是一个不会编程、不懂 AI 的普通用户。平时喜欢在微信收藏文章，但每次要存到 Obsidian 都太麻烦了——

```
复制链接 → 打开浏览器 → 黏贴地址 → 等页面加载 → Obsidian Web Clipper 保存
```

太长了。就想找个"点一下就完事"的办法，折腾了好几天，终于搞出来了这个。

## 它有什么用

把上面那 5 步变成 2 步：

```
微信收藏 → 右键复制链接 → 点一下 Dock 上的图标 → 搞定 ✅
```

就这么简单。

> 省掉了：打开浏览器、黏贴地址、等页面加载、再点 Web Clipper。

## 适合什么人

跟我一样的人——**不会写代码、不想折腾、只是想把微信收藏的文章存到 Obsidian 里慢慢看。**

## 怎么用

### 第一种：Dock 上点一下（推荐，最简单）

1. 把 `WeChat剪藏.app` **拖到屏幕底部的 Dock 栏**固定住
2. 在微信收藏里找到一篇文章，**右键 → 复制链接**
3. 点一下 Dock 上这个绿色图标
4. 弹窗告诉你「已保存到 Obsidian」→ 搞定

### 第二种：跟我说话（如果你在用 WorkBuddy）

直接跟我说：

> "帮我把微信收藏保存到 Obsidian"

我就自动帮你搞定。

### 第三种：打开终端敲命令（稍微复杂一点）

```bash
# 从剪贴板里读链接
python3 scripts/save_current_wechat_favorite.py --from-clipboard

# 或者直接给个链接
python3 scripts/save_current_wechat_favorite.py --url 'https://mp.weixin.qq.com/...'
```

## 保存到哪里了

```
知识库/
├── 01-Inbox/待处理/微信收藏/    ← 笔记存在这里
└── 40-附件资产/images/wechat-clipper/  ← 图片存在这里
```

每篇文章都会自动带上标签 `#微信收藏` `#待处理` `#网页剪藏`，方便以后整理。

## 能保存什么

- ✅ **公众号文章** → 标题、作者、发布时间、正文、图片，全部保留
- ⚠️ **视频号** → 只有链接和标记，视频本身存不了
- ⚠️ **小程序** → 同上，只能存个链接

## 技术方面（小白可以跳过）

这个工具是用 Python 写的，调用了 macOS 的一些功能（读取剪贴板、显示弹窗）。如果你也想像这样自己折腾：

```bash
pip3 install pyobjc-framework-Cocoa rumps Pillow
```

## 项目里都有什么

```
wechat-obsidian-clipper/
├── WeChat剪藏.app        ← 点它就能用
├── README.md              ← 就是你现在看的这个
├── SKILL.md               ← 给 WorkBuddy 用的配置
├── scripts/
│   └── save_current_wechat_favorite.py  ← 核心脚本
└── assets/
    ├── icon.png           ← 应用图标
    └── icon.icns
```

## 注意事项

- **只有 Mac 能用**（因为用了 macOS 的一些功能）
- 不要用它读取微信的数据库，我没想那么复杂
- 你的文章只保存在你自己的电脑上，不会上传到任何服务器
- 这篇文章是我的第一个 GitHub 项目，肯定有很多不完善的地方。**欢迎提 Issue 告诉我！**

## License

MIT —— 随便用，随便改。
