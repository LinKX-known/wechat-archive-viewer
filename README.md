# WeChat Archive Viewer

本地微信聊天记录 + 朋友圈查看器（Alpha 替代品）。数据全部留在本机。

## 快速开始

1. 双击 **`start.bat`**（守护模式：进程挂掉会自动重启）
2. 浏览器自动打开 http://127.0.0.1:3000
3. 停止服务：双击 **`stop.bat`**

> 首次启动后端需要加载约 1.2 万条朋友圈数据，约 10-60 秒，属正常现象。

## 功能

| 模块 | 说明 |
|------|------|
| 💬 聊天 | 按联系人查看聊天记录，支持图片/语音/视频/表情/链接 |
| 🌐 朋友圈 | 好友列表 + 时间线，**月份下拉框可直接跳转任意月份**，含点赞/评论/图片/视频 |
| 🔍 搜索 | 全文检索聊天记录 |
| 🤖 AI | 基于聊天记录的 RAG 问答（需配置 DeepSeek API Key） |

## 数据同步

脚本**默认不自动解密**（保证浏览流畅）。有新数据时：

- 点页面右上角 **🔄 同步** 按钮，或
- 调用 `POST /api/sync/trigger`

同步会重新解密微信数据库并热重载，无需重启服务。

## 目录结构

```
WECHAT/
├── start.bat / stop.bat      # 一键启停（守护模式）
├── run.ps1                   # 启动器 + 自动重启守护
├── backend/                  # FastAPI 后端
│   ├── app/services/
│   │   ├── db_service.py     # 聊天记录读取
│   │   ├── sns_service.py    # 朋友圈解析（月份统计/时间过滤）
│   │   ├── image_proxy.py    # 图片/视频 CDN下载 + ISAAC-64 解密
│   │   ├── wal_decrypt.py    # SQLCipher 4 解密（含 WAL）
│   │   └── sync_service.py   # 文件监控 + 手动同步
│   └── image_cache/          # 解密后的图片缓存
├── frontend/                 # React + Vite 前端
└── logs/                     # 运行日志
```

## API

| 端点 | 说明 |
|------|------|
| `GET /api/sessions` | 会话列表 |
| `GET /api/messages/{username}` | 聊天记录 |
| `GET /api/moments` | 朋友圈（支持 `username`/`start_time`/`end_time`/`limit`/`offset`） |
| `GET /api/moments/months` | 按月统计（月份导航） |
| `GET /api/moments/count` | 筛选条件下的总数 |
| `GET /api/moments/users` | 发过朋友圈的好友 |
| `POST /api/search` | 搜索聊天记录 |
| `POST /api/chat` | AI 对话 |
| `GET /api/sync/status` | 同步状态 |
| `POST /api/sync/trigger` | 手动触发同步 |

## 已知限制

- **图片有效期**：微信朋友圈图片的 CDN 访问令牌有时效。近期帖子的图片正常显示；较早帖子（约数月前）令牌已失效，显示「已过期」占位。
- **朋友圈本地数据**：微信会清理本地过旧的朋友圈缓存，工具能显示的仅限于本机数据库中仍存在的内容。
- **同名联系人**：若两个不同微信号设置了相同备注，列表会以 `备注·wxid后6位` 区分，数据独立。

## 技术要点

- **数据库**：SQLCipher 4（AES-256-CBC + HMAC-SHA512，PBKDF2 256000 轮）
- **图片解密**：CDN 下载后 ISAAC-64 流密码 XOR（WASM 实现，进程常驻复用）
- **密钥**：从微信进程内存提取的账户级密钥，保存在 `backend/image_keys.json`

## ⚠️ 隐私与合规

- 仅用于读取**自己账号**的本地数据
- `image_keys.json` 与解密后的数据库等同于账号凭证，请勿分享
- 不要将解密数据上传到公开位置
