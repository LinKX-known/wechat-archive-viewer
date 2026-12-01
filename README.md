# WeChat Archive Viewer (微信聊天记录查看器)

Alpha 替代品 —— 本地微信聊天记录查看、搜索与 AI 对话工具。

## 功能

- 💬 **聊天记录浏览** — 按联系人查看，气泡式 UI，按日期分组
- 🔍 **全文搜索** — 跨所有联系人搜索聊天记录，高亮匹配
- 🤖 **AI 对话** — 基于聊天记录的 RAG 问答（DeepSeek API）
- 📊 **会话列表** — 按时间排序，显示昵称/备注/摘要/头像

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python FastAPI + SQLite + zstandard |
| 前端 | React + Vite + TailwindCSS |
| AI | DeepSeek API + RAG |
| 数据 | 已解密的微信 SQLCipher 4 数据库 |

## 快速开始

### 前置条件

1. 微信 PC 客户端已安装并登录
2. 使用 [wcdb-key-tool](https://github.com/TANGandXUE/wcdb-key-tool) 提取密钥并解密数据库
3. Python 3.10+、Node.js 18+

### 一键启动

```bash
# Windows
start.bat

# 或手动启动
# 后端
cd backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 前端
cd frontend && npx vite --host 127.0.0.1 --port 3000
```

### 访问

- **前端界面**: http://127.0.0.1:3000
- **API 文档**: http://127.0.0.1:8000/docs

## 配置

编辑 `backend/.env`：

```env
# 微信数据路径
DECRYPTED_DB_DIR=C:\path\to\decrypted
WECHAT_WXID=wxid_your_wxid

# DeepSeek API（AI 对话需要）
DEEPSEEK_API_KEY=sk-your-key-here
```

## 项目结构

```
WECHAT/
├── backend/
│   ├── app/
│   │   ├── api/routes.py       # API 路由
│   │   ├── core/config.py      # 配置
│   │   ├── models/schemas.py   # 数据模型
│   │   ├── services/
│   │   │   ├── db_service.py   # 数据库读取
│   │   │   └── ai_service.py   # AI 对话
│   │   └── main.py             # FastAPI 入口
│   ├── .env                    # 配置文件
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/         # React 组件
│   │   ├── services/api.js     # API 调用
│   │   ├── App.jsx             # 主应用
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
├── start.bat                   # 一键启动
└── README.md
```

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/sessions` | 获取会话列表 |
| GET | `/api/messages/{username}` | 获取聊天记录 |
| POST | `/api/search` | 搜索消息 |
| POST | `/api/chat` | AI 对话 |
| GET | `/api/contacts/search?q=` | 搜索联系人 |
| GET | `/api/health` | 健康检查 |

## ⚠️ 安全提醒

- 仅限读取**自己的**微信数据
- `all_keys.json` 包含解密密钥，请妥善保管
- 不要将解密后的数据上传到公开场所
