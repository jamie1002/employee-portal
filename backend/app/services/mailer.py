"""≒ Node 版 services/mailer.service.js。容錯發信：SMTP 未設定時走模擬分支並記錄日誌，
SMTP 已設定但發送失敗時僅記錄錯誤。兩種情況皆回傳成功結果，呼叫端不得以此決定 API 成敗。
"""
import aiosmtplib
from email.message import EmailMessage

from app.config.settings import settings
from app.utils.logger import logger

APP_URL = (settings.CORS_ORIGINS.split(",")[0].strip() if settings.CORS_ORIGINS else None) or "http://localhost:5173"


def _is_smtp_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASS)


def _summarize(text: str | None, max_length: int = 80) -> str:
    if not text:
        return ""
    return f"{text[:max_length]}…" if len(text) > max_length else text


async def send_mail(to: str, subject: str, text: str, html: str) -> dict:
    if not _is_smtp_configured():
        logger.info(
            f"【模擬發信】未設定 SMTP，改以日誌輸出信件內容 —— 收件者：{to}，主旨：{subject}，"
            f"內文摘要：{_summarize(text)}",
            to=to,
            subject=subject,
        )
        return {"ok": True, "simulated": True}

    try:
        message = EmailMessage()
        message["From"] = settings.SMTP_FROM or "Employee Portal <no-reply@example.com>"
        message["To"] = to
        message["Subject"] = subject
        message.set_content(text)
        message.add_alternative(html, subtype="html")

        await aiosmtplib.send(
            message,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT or 587,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASS,
            start_tls=True,
        )
        return {"ok": True, "simulated": False}
    except Exception as error:  # noqa: BLE001 - 容錯發信，任何例外都只記錄不外拋
        logger.error("發送通知信失敗", err=str(error), to=to, subject=subject)
        return {"ok": False, "error": str(error)}


def build_account_created_mail(name: str, email: str) -> dict:
    """新帳號通知信：僅含登入用電子郵件與系統網址，刻意不含明文密碼。"""
    subject = "Employee Portal 帳號已建立"
    text = (
        f"{name} 您好：\n\n"
        f"系統管理者已為您建立 Employee Portal 帳號。\n"
        f"登入電子郵件：{email}\n"
        f"系統網址：{APP_URL}\n\n"
        f"首次登入需修改密碼，請使用管理者提供的初始密碼登入後依畫面指示完成設定。"
    )
    html = (
        f"<p>{name} 您好：</p>"
        f"<p>系統管理者已為您建立 Employee Portal 帳號。</p>"
        f"<p>登入電子郵件：{email}</p>"
        f'<p>系統網址：<a href="{APP_URL}">{APP_URL}</a></p>'
        f"<p>首次登入需修改密碼，請使用管理者提供的初始密碼登入後依畫面指示完成設定。</p>"
    )
    return {"to": email, "subject": subject, "text": text, "html": html}
