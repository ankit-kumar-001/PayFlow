import pytest
from fastapi.testclient import TestClient

def test_full_flow(client: TestClient):
    # 1. Signup
    signup_res = client.post("/auth/signup", json={
        "email": "test@example.com",
        "password": "password123",
        "full_name": "Test User"
    })
    assert signup_res.status_code == 201
    
    # 2. Login
    login_res = client.post("/auth/login", json={
        "email": "test@example.com",
        "password": "password123"
    })
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # 3. Create Merchant
    merchant_res = client.post("/merchants", json={
        "business_name": "Test Business"
    }, headers=headers)
    assert merchant_res.status_code == 201
    merchant_data = merchant_res.json()
    api_key = merchant_data["api_key"]
    api_secret = merchant_data["api_secret"]
    
    # Switch to merchant API key for API calls
    merchant_headers = {
        "x-api-key": api_key,
        "x-api-secret": api_secret
    }
    
    # 4. Create Payment Link
    link_res = client.post("/payment-links", json={
        "amount": 100.50,
        "currency": "USD",
        "description": "Test Item"
    }, headers=merchant_headers)
    assert link_res.status_code == 201
    link_data = link_res.json()
    link_id = link_data["id"]
    
    # 5. Pay Payment Link (Public)
    pay_res = client.post(f"/payment-links/{link_id}/pay", json={
        "payment_method": "card",
        "simulate_failure": False
    })
    assert pay_res.status_code == 201
    tx_data = pay_res.json()
    tx_id = tx_data["id"]
    assert tx_data["status"] == "success"
    
    # 6. Refund Transaction
    refund_res = client.post(f"/transactions/{tx_id}/refunds", json={
        "amount": 50.25,
        "reason": "Customer requested"
    }, headers=merchant_headers)
    assert refund_res.status_code == 201
    refund_data = refund_res.json()
    assert refund_data["status"] == "success"

def test_rate_limit(client: TestClient):
    # Attempt to hit an endpoint multiple times to trigger rate limit
    # The login endpoint has a rate limit of 10 requests per minute
    for _ in range(15):
        res = client.post("/auth/login", json={
            "email": "test_rate_limit@example.com",
            "password": "wrong_password"
        })
        if res.status_code == 429:
            assert res.json()["detail"] == "Too Many Requests"
            return
            
    pytest.fail("Rate limit was not triggered")


def _merchant_headers(client: TestClient) -> dict:
    client.post("/auth/signup", json={
        "email": "refund@example.com", "password": "password123", "full_name": "Refund User"
    })
    token = client.post("/auth/login", json={
        "email": "refund@example.com", "password": "password123"
    }).json()["access_token"]
    merchant = client.post("/merchants", json={"business_name": "Refund Biz"},
                           headers={"Authorization": f"Bearer {token}"}).json()
    return {"x-api-key": merchant["api_key"], "x-api-secret": merchant["api_secret"]}


def _new_link(client: TestClient, headers: dict) -> str:
    res = client.post("/payment-links", json={
        "amount": 100.00, "currency": "USD", "description": "Item"
    }, headers=headers)
    return res.json()["id"]


def _transaction_count(link_id: str) -> int:
    from app.db.pool import get_conn, release_conn
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM transactions WHERE payment_link_id = %s", (link_id,))
            return cur.fetchone()[0]
    finally:
        release_conn(conn)


def test_cannot_pay_fully_refunded_link(client: TestClient):
    headers = _merchant_headers(client)
    link_id = _new_link(client, headers)

    pay = client.post(f"/payment-links/{link_id}/pay",
                      json={"payment_method": "card", "simulate_failure": False})
    assert pay.status_code == 201
    refund = client.post(f"/transactions/{pay.json()['id']}/refunds", json={}, headers=headers)
    assert refund.status_code == 201

    again = client.post(f"/payment-links/{link_id}/pay",
                        json={"payment_method": "card", "simulate_failure": False})
    assert again.status_code == 409
    assert _transaction_count(link_id) == 1  # no new transaction was created


def test_failed_payment_can_be_retried(client: TestClient):
    headers = _merchant_headers(client)
    link_id = _new_link(client, headers)

    failed = client.post(f"/payment-links/{link_id}/pay",
                         json={"payment_method": "card", "simulate_failure": True})
    assert failed.status_code == 201 and failed.json()["status"] == "failed"

    retry = client.post(f"/payment-links/{link_id}/pay",
                        json={"payment_method": "card", "simulate_failure": False})
    assert retry.status_code == 201 and retry.json()["status"] == "success"
