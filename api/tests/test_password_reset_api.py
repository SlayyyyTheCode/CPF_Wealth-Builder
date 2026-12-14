"""Self-service password reset by emailed one-time link."""
import re
from datetime import timedelta

import pytest

from app.core import mailer
from app.core.config import settings
from app.models.password_reset import PasswordResetToken


def _member(**over):
    base = {"name": "J", "dob": "1995-12-01", "monthly_gross_wage": 5000,
            "employment_status": "employee",
            "balances": {"OA": 1, "SA": 1, "MA": 1, "RA": 0},
            "password": "oldpassword", "email": "jane@example.com"}
    return {**base, **over}


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.test")
    monkeypatch.setattr(settings, "MAIL_FROM", "no-reply@app.test")
    monkeypatch.setattr(settings, "APP_BASE_URL", "https://web.test/")
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, body: sent.append((to, body)))
    return sent


def _create(c, **over):
    return c.post("/members", json=_member(**over)).json()["id"]


def _token(outbox):
    return re.search(r"https://web\.test/reset-password#token=(\S+)", outbox[-1][1]).group(1)


def _works(c, mid, pw):
    return c.post(f"/members/{mid}/verify-password", json={"password": pw}).json()["ok"]


def test_email_is_only_ever_returned_masked(client):
    body = client.post("/members", json=_member()).json()
    assert body["email_masked"] == "j***@example.com" and body["has_email"] is True
    assert "jane@example.com" not in client.get(f"/members/{body['id']}").text
    assert "jane@example.com" not in client.get("/members").text


@pytest.mark.parametrize("bad", ["nope", "a@b", "a@b.com, c@d.com", "a@b.com\nBcc: x@y.com"])
def test_malformed_email_is_rejected(anon_client, bad):
    assert anon_client.post("/members", json=_member(email=bad)).status_code == 422


def test_reset_emails_the_registered_address_and_sets_the_new_password(anon_client, outbox):
    mid = _create(anon_client)
    assert anon_client.post(f"/members/{mid}/forgot-password").status_code == 200
    assert outbox[-1][0] == "jane@example.com"
    r = anon_client.post("/password-reset/confirm", json={"token": _token(outbox), "password": "brandnewpw"})
    assert r.json() == {"reset": True, "member_id": mid}
    assert _works(anon_client, mid, "brandnewpw") and not _works(anon_client, mid, "oldpassword")


def test_reset_link_works_once(anon_client, outbox):
    mid = _create(anon_client)
    anon_client.post(f"/members/{mid}/forgot-password")
    body = {"token": _token(outbox), "password": "brandnewpw"}
    assert anon_client.post("/password-reset/confirm", json=body).status_code == 200
    assert anon_client.post("/password-reset/confirm", json=body).status_code == 400


def test_expired_and_made_up_links_are_refused(anon_client, outbox, db_session):
    mid = _create(anon_client)
    anon_client.post(f"/members/{mid}/forgot-password")
    row = db_session.query(PasswordResetToken).one()
    row.expires_at -= timedelta(hours=1)
    db_session.commit()
    for token in (_token(outbox), "x" * 43):
        r = anon_client.post("/password-reset/confirm", json={"token": token, "password": "brandnewpw"})
        assert r.status_code == 400
    assert _works(anon_client, mid, "oldpassword")


def test_only_the_token_hash_is_stored(anon_client, outbox, db_session):
    mid = _create(anon_client)
    anon_client.post(f"/members/{mid}/forgot-password")
    assert db_session.query(PasswordResetToken).one().token_hash != _token(outbox)


def test_reset_lifts_a_brute_force_lockout(anon_client, outbox):
    mid = _create(anon_client)
    for _ in range(5):
        anon_client.post(f"/members/{mid}/verify-password", json={"password": "wrong"})
    anon_client.post(f"/members/{mid}/forgot-password")
    anon_client.post("/password-reset/confirm", json={"token": _token(outbox), "password": "brandnewpw"})
    assert _works(anon_client, mid, "brandnewpw")


def test_no_more_than_three_emails_an_hour(anon_client, outbox):
    mid = _create(anon_client)
    codes = [anon_client.post(f"/members/{mid}/forgot-password").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429] and len(outbox) == 3


def test_no_email_on_file(anon_client, outbox):
    mid = _create(anon_client, email="")
    assert anon_client.post(f"/members/{mid}/forgot-password").status_code == 409
    assert outbox == []


def test_reset_is_off_until_mail_is_configured(anon_client, monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    mid = _create(anon_client)
    assert anon_client.post(f"/members/{mid}/forgot-password").status_code == 503


def test_send_failure_is_reported_and_leaves_no_token(anon_client, outbox, monkeypatch, db_session):
    def boom(*a):
        raise OSError("smtp down")
    monkeypatch.setattr(mailer, "send_email", boom)
    mid = _create(anon_client)
    assert anon_client.post(f"/members/{mid}/forgot-password").status_code == 502
    assert db_session.query(PasswordResetToken).count() == 0


def _unlock(c, mid, pw="oldpassword"):
    tok = c.post(f"/members/{mid}/verify-password", json={"password": pw}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def test_member_cannot_change_the_registered_email_but_admin_can(anon_client, client, outbox):
    mid = _create(anon_client)
    r = anon_client.put(f"/members/{mid}", json={"email": "evil@example.com"}, headers=_unlock(anon_client, mid))
    assert r.json()["email_masked"] == "j***@example.com"
    assert client.put(f"/members/{mid}", json={"email": "new@example.com"}).json()["email_masked"] == "n***@example.com"


def test_stranger_cannot_plant_an_email_on_an_open_profile(anon_client):
    mid = _create(anon_client, password=None, email=None)
    r = anon_client.put(f"/members/{mid}", json={"email": "evil@example.com"})
    assert r.json()["has_email"] is False


def test_member_can_add_a_missing_email_once_protected(anon_client):
    mid = _create(anon_client, email=None)
    r = anon_client.put(f"/members/{mid}", json={"email": "jane@example.com"}, headers=_unlock(anon_client, mid))
    assert r.json()["has_email"] is True


def test_changing_the_email_cancels_links_already_sent(anon_client, client, outbox):
    mid = _create(anon_client)
    anon_client.post(f"/members/{mid}/forgot-password")
    old = _token(outbox)
    client.put(f"/members/{mid}", json={"email": "new@example.com"})
    assert anon_client.post("/password-reset/confirm", json={"token": old, "password": "brandnewpw"}).status_code == 400


def test_deleting_a_member_removes_their_reset_tokens(anon_client, client, outbox, db_session):
    mid = _create(anon_client)
    anon_client.post(f"/members/{mid}/forgot-password")
    assert client.delete(f"/members/{mid}").status_code == 204
    assert db_session.query(PasswordResetToken).count() == 0
