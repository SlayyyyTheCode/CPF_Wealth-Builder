"""Outgoing mail over SMTP (standard library only)."""
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import settings


def mail_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.MAIL_FROM and settings.APP_BASE_URL)


def send_email(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.MAIL_FROM, to, subject
    msg.set_content(body)
    context = ssl.create_default_context()
    if settings.SMTP_PORT == 465:
        server = smtplib.SMTP_SSL(settings.SMTP_HOST, 465, timeout=10, context=context)
    else:
        server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
    with server:
        if settings.SMTP_PORT != 465:
            server.starttls(context=context)  # never send credentials in clear
        if settings.SMTP_USER:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(msg)
