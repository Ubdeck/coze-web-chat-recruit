# Coze Web Chat DPTech

一个带邮箱登录的 Coze 网页客服项目。

默认只允许 `@dptech.com` 邮箱登录，登录后才可以进入聊天页面。

## 本地运行

```bat
install.bat
run.bat
```

## 环境变量

先把 `.env.example` 复制为 `.env`，再填写下面这些内容：

- `COZE_API_TOKEN`
- `COZE_BOT_ID`
- `COZE_API_BASE`
- `FLASK_SECRET_KEY`
- `ALLOWED_EMAIL_SUFFIX`

默认邮箱后缀是：

```env
ALLOWED_EMAIL_SUFFIX=@dptech.com
```

## 目录说明

- `app.py`：Flask 服务入口，负责登录、登出、聊天接口和会话管理
- `templates/login.html`：登录页
- `templates/index.html`：聊天页
- `public/assets/avatars/`：机器人和用户头像资源
- `.env.example`：环境变量示例
- `vercel.json`：Vercel 部署配置

## 部署

这个项目可以直接上传到 GitHub，再连接到 Vercel 部署。
