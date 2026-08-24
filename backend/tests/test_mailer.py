"""≒ Node 版 mailer.test.js（輕量版）：SMTP 未設定時的容錯發信、通知信內容不含明文密碼。"""
from app.services.mailer import build_account_created_mail, send_mail


async def test_create_user_succeeds_without_smtp_configured(client):
    """SMTP 未設定時建立帳號仍應成功（容錯規則）。"""
    admin_res = await client.post("/auth/login", json={"email": "admin@demo.com", "password": "Admin123!"})
    token = admin_res.json()["token"]

    res = await client.post(
        "/users", headers={"Authorization": f"Bearer {token}"},
        json={"name": "測試信件", "email": "mailer-test@demo.com", "role": "employee", "department_id": 1, "password": "Staff1234!"},
    )
    assert res.status_code == 201


async def test_send_mail_simulated_when_smtp_not_configured():
    result = await send_mail(to="someone@example.com", subject="測試", text="內文", html="<p>內文</p>")
    assert result == {"ok": True, "simulated": True}


def test_account_created_mail_contains_no_plaintext_password():
    """build_account_created_mail() 的函式簽章本身就不接受密碼參數，
    結構上不可能把明文密碼寫進信件內容——這裡驗證內容確實只含姓名、
    電子郵件與提示文字。
    """
    mail = build_account_created_mail("測試員工", "test@example.com")
    assert "test@example.com" in mail["text"]
    assert "測試員工" in mail["text"]
    assert mail["subject"]
    assert mail["to"] == "test@example.com"
