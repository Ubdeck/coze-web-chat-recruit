from __future__ import annotations

import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

from cozepy import COZE_CN_BASE_URL, ChatEventType, Coze, Message, TokenAuth


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "coze-web-chat-dev-secret")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)  # type: ignore[assignment]
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.getenv("SESSION_COOKIE_SECURE", "false").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}


def _env(name: str, default: str) -> str:
    return os.getenv(name, default).strip() or default


def build_ui_config() -> dict[str, str]:
    return {
        "brand_name": _env("BRAND_NAME", "Dptech Assistant"),
        "chat_title": _env("CHAT_TITLE", "内部咨询助手"),
        "chat_subtitle": _env("CHAT_SUBTITLE", "请使用公司邮箱登录后开始对话"),
        "bot_display_name": _env("BOT_DISPLAY_NAME", "咨询助手"),
        "bot_status_text": _env("BOT_STATUS_TEXT", "在线响应"),
        "bot_avatar_path": _env("BOT_AVATAR_PATH", "/assets/avatars/kefu.jpg"),
        "user_display_name": _env("USER_DISPLAY_NAME", "访客"),
        "user_avatar_path": _env("USER_AVATAR_PATH", "/assets/avatars/user-default.svg"),
        "welcome_message": _env("WELCOME_MESSAGE", "你好，这里是内部咨询助手，请输入你的问题。"),
        "allowed_email_suffix": _env("ALLOWED_EMAIL_SUFFIX", "@dptech.com"),
    }


def get_client() -> Coze:
    token = os.getenv("COZE_API_TOKEN", "").strip()
    base_url = os.getenv("COZE_API_BASE", COZE_CN_BASE_URL).strip() or COZE_CN_BASE_URL
    if not token:
        raise RuntimeError("Missing COZE_API_TOKEN")
    return Coze(auth=TokenAuth(token), base_url=base_url)


def get_bot_id() -> str:
    bot_id = os.getenv("COZE_BOT_ID", "").strip()
    if not bot_id:
        raise RuntimeError("Missing COZE_BOT_ID")
    return bot_id


def get_conversation_id(client: Coze) -> str:
    conversation_id = session.get("conversation_id")
    if conversation_id:
        return conversation_id
    conversation = client.conversations.create()
    session["conversation_id"] = conversation.id
    return conversation.id


def get_user_id() -> str:
    user_id = session.get("user_id")
    if user_id:
        return user_id
    user_id = f"web_{uuid.uuid4().hex}"
    session["user_id"] = user_id
    return user_id


def is_logged_in() -> bool:
    return bool(session.get("logged_in"))


def allowed_email(email: str) -> bool:
    email = email.strip().lower()
    suffix = _env("ALLOWED_EMAIL_SUFFIX", "@dptech.com").lower()
    return email.endswith(suffix) and len(email) > len(suffix)


@app.get("/assets/<path:filename>")
def assets(filename: str):
    return send_from_directory(BASE_DIR / "public" / "assets", filename)


@app.get("/")
def index():
    if not is_logged_in():
        return redirect(url_for("login"))
    return render_template("index.html", ui=build_ui_config(), user_email=session.get("user_email", ""))


@app.get("/login")
def login():
    if is_logged_in():
        return redirect(url_for("index"))
    return render_template("login.html", ui=build_ui_config())


@app.post("/login")
def do_login():
    payload = request.get_json(silent=True) or {}
    email = str(payload.get("email", "")).strip()
    suffix = _env("ALLOWED_EMAIL_SUFFIX", "@dptech.com")

    if not email:
        return jsonify({"ok": False, "error": "请输入邮箱"}), 400
    if not allowed_email(email):
        return jsonify({"ok": False, "error": f"仅支持 {suffix} 邮箱登录"}), 400

    session["logged_in"] = True
    session["user_email"] = email.lower()
    session.pop("conversation_id", None)
    session.pop("user_id", None)
    return jsonify({"ok": True, "redirect": url_for("index")})


@app.post("/logout")
def logout():
    session.clear()
    return jsonify({"ok": True, "redirect": url_for("login")})


@app.get("/api/health")
def api_health():
    return jsonify({"ok": True, "service": "coze-web-chat-dptech"})


@app.post("/api/chat")
def api_chat():
    if not is_logged_in():
        return jsonify({"error": "unauthorized"}), 401

    try:
        payload = request.get_json(silent=True) or {}
        user_message = str(payload.get("message", "")).strip()
        if not user_message:
            return jsonify({"error": "message is required"}), 400
        if len(user_message) > 4000:
            return jsonify({"error": "message is too long"}), 400

        client = get_client()
        bot_id = get_bot_id()
        conversation_id = get_conversation_id(client)
        user_id = get_user_id()

        chunks: list[str] = []
        stream = client.chat.stream(
            bot_id=bot_id,
            user_id=user_id,
            conversation_id=conversation_id,
            additional_messages=[Message.build_user_question_text(user_message)],
        )
        for event in stream:
            if event.event == ChatEventType.CONVERSATION_MESSAGE_DELTA and getattr(event, "message", None):
                text = event.message.content or ""
                if text:
                    chunks.append(text)

        answer = "".join(chunks).strip()
        if not answer:
            return jsonify({"error": "Coze returned no text content"}), 502

        return jsonify({"reply": answer})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.post("/api/reset")
def api_reset():
    if not is_logged_in():
        return jsonify({"error": "unauthorized"}), 401
    session.pop("conversation_id", None)
    return jsonify({"ok": True})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    debug = _env("FLASK_DEBUG", "false").lower() in {"1", "true", "yes", "on"}
    app.run(host="0.0.0.0", port=port, debug=debug, use_reloader=False)
