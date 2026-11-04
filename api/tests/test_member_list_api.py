def _payload(name="Lim"):
    return {"name": name, "dob": "1986-01-01", "monthly_gross_wage": 6000,
            "employment_status": "employee",
            "balances": {"OA": 50000, "SA": 30000, "MA": 20000, "RA": 0}}


def test_list_members_empty(client):
    assert client.get("/members").json() == []


def test_list_members_summary_shape(client):
    client.post("/members", json=_payload("Lim"))
    client.post("/members", json=_payload("Nurul"))
    rows = client.get("/members").json()
    assert len(rows) == 2
    row = rows[0]
    assert set(row) >= {"id", "name", "dob", "employment_status", "current_total", "latest_run"}
    assert row["current_total"] == 100000.0   # 50000+30000+20000+0
    assert row["latest_run"] is None          # not yet simulated


def test_list_includes_latest_run_after_simulate(client):
    mid = client.post("/members", json={
        "name": "Lim", "dob": "1972-01-01", "monthly_gross_wage": 6000,
        "employment_status": "employee",
        "balances": {"OA": 100000, "SA": 150000, "MA": 60000, "RA": 0}}).json()["id"]
    client.post(f"/members/{mid}/simulate", json={"end_age": 90})
    row = next(r for r in client.get("/members").json() if r["id"] == mid)
    assert row["latest_run"] is not None
    assert "readiness" in row["latest_run"]
    assert "cpf_life_monthly" in row["latest_run"]


def test_list_uses_the_newest_run_not_an_older_one(client):
    mid = client.post("/members", json=_payload()).json()["id"]
    client.post(f"/members/{mid}/simulate", json={"end_age": 90, "retirement_sum_target": "BRS"})
    client.post(f"/members/{mid}/simulate", json={"end_age": 90, "retirement_sum_target": "ERS"})
    runs = client.get(f"/members/{mid}/simulations").json()
    newest = max(runs, key=lambda r: r["id"])
    row = next(r for r in client.get("/members").json() if r["id"] == mid)
    full = client.get(f"/simulations/{newest['id']}").json()["result"]
    assert row["latest_run"]["total_at_payout"] == full["ra_at_payout"]
    assert row["latest_run"]["cpf_life_monthly"] == full["cpf_life"].get("monthly_payout")


def test_list_query_count_does_not_grow_with_members(client, db_session):
    from sqlalchemy import event

    for i in range(6):
        mid = client.post("/members", json=_payload(f"M{i}")).json()["id"]
        client.post(f"/members/{mid}/simulate", json={"end_age": 90})
    seen = []
    engine = db_session.get_bind()
    listener = lambda *a: seen.append(1)  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        assert client.get("/members").status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert len(seen) <= 3  # members + latest-runs (+ at most one auth lookup), never N
