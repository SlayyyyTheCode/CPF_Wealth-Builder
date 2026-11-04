"""GET /members/{id}/bootstrap — one round trip instead of four."""


def _member(**over):
    base = {"name": "A", "dob": "1986-01-01", "monthly_gross_wage": 6000,
            "employment_status": "employee",
            "balances": {"OA": 50000, "SA": 30000, "MA": 20000, "RA": 0}}
    return {**base, **over}


def test_bootstrap_matches_the_individual_endpoints(client):
    mid = client.post("/members", json=_member()).json()["id"]
    b = client.get(f"/members/{mid}/bootstrap").json()

    assert b["member"] == client.get(f"/members/{mid}").json()

    sim = client.post(f"/members/{mid}/simulate", json={"end_age": 91, "persist": False}).json()
    assert b["simulation"]["result"] == sim["result"]
    assert b["simulation"]["member_id"] == mid

    assert b["analysis"] == client.post(f"/members/{mid}/analysis", json={}).json()
    assert b["policy"] == client.get(f"/policy/active?year={b['year']}").json()


def test_bootstrap_does_not_persist_a_simulation_run(client):
    mid = client.post("/members", json=_member()).json()["id"]
    client.get(f"/members/{mid}/bootstrap")
    assert client.get(f"/members/{mid}/simulations").json() == []


def test_bootstrap_404_for_unknown_member(client):
    assert client.get("/members/9999/bootstrap").status_code == 404


def test_bootstrap_honours_the_member_password_gate(client, anon_client):
    mid = client.post("/members", json=_member(password="secret1")).json()["id"]
    assert anon_client.get(f"/members/{mid}/bootstrap").status_code == 401
    tok = anon_client.post(f"/members/{mid}/verify-password", json={"password": "secret1"}).json()["token"]
    ok = anon_client.get(f"/members/{mid}/bootstrap", headers={"Authorization": f"Bearer {tok}"})
    assert ok.status_code == 200 and ok.json()["member"]["id"] == mid


def test_bootstrap_degrades_when_a_projection_cannot_run(client):
    mid = client.post("/members", json=_member(employment_status="self-employed")).json()["id"]
    r = client.get(f"/members/{mid}/bootstrap")
    assert r.status_code == 200
    body = r.json()
    assert body["member"]["id"] == mid and body["policy"] is not None
    assert body["simulation"] is None and body["analysis"] is None


def test_bootstrap_uses_a_single_db_session_worth_of_queries(client, db_session):
    from sqlalchemy import event

    mid = client.post("/members", json=_member()).json()["id"]
    seen = []
    engine = db_session.get_bind()
    fn = lambda *a: seen.append(1)  # noqa: E731
    event.listen(engine, "before_cursor_execute", fn)
    try:
        assert client.get(f"/members/{mid}/bootstrap").status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", fn)
    # 4 separate calls cost ~9 queries on 4 connections; one call must stay small.
    assert len(seen) <= 6
