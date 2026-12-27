from fastapi.testclient import TestClient


def test_openapi_advertises_http_bearer_not_password_flow(client: TestClient):
    response = client.get("/openapi.json")
    assert response.status_code == 200

    openapi = response.json()
    scheme = openapi["components"]["securitySchemes"]["HTTPBearer"]
    assert scheme["type"] == "http"
    assert scheme["scheme"] == "bearer"
    assert "flows" not in scheme
    assert "POST /auth/login" in scheme["description"]
    assert "access_token" in scheme["description"]
    assert openapi["paths"]["/auth/me"]["get"]["security"] == [
        {"HTTPBearer": []}
    ]


def test_json_login_token_authenticates_me(client: TestClient):
    signup_res = client.post("/auth/signup", json={
        "email": "swagger@example.com",
        "password": "password123",
        "full_name": "Swagger User",
    })
    assert signup_res.status_code == 201

    login_res = client.post("/auth/login", json={
        "email": "swagger@example.com",
        "password": "password123",
    })
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    me_res = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "swagger@example.com"

    assert client.get("/auth/me").status_code == 401
    invalid_res = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer not-a-valid-token"},
    )
    assert invalid_res.status_code == 401
