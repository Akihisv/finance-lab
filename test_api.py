"""Teste rapidement l'API sans Postman.
Utilise le module standard `http.client` (pas de dÃ©pendance externe).

Usage:
    python test_api.py

Cela envoie les mÃªmes requÃªtes que les tests Postman C.2 et affiche
les codes HTTP obtenus. C'est utile quand Postman est indisponible
ou pour vÃ©rifier rapidement que l'API tourne.
"""
import http.client
import json
import time

HOST = "127.0.0.1"
PORT = 8000


def req(method, path, body=None, token=None):
    conn = http.client.HTTPConnection(HOST, PORT, timeout=10)
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    payload = json.dumps(body) if body else None
    conn.request(method, path, body=payload, headers=headers)
    resp = conn.getresponse()
    data = resp.read().decode("utf-8")
    conn.close()
    return resp.status, data


def test(name, method, path, expected, body=None, token=None):
    status, data = req(method, path, body, token)
    ok = status == expected
    mark = "OK" if ok else "FAIL"
    print(f"  [{mark}] {name}: {method} {path} -> {status} (attendu {expected})")
    if not ok:
        print(f"        rÃ©ponse: {data[:200]}")
    return ok


def main():
    print("=== Tests C.2 (authentification + rÃ´les) ===\n")

    # 1. Login admin
    status, data = req("POST", "/login", {"login": "admin", "mot_de_passe": "admin123"})
    ok = status == 200
    print(f"  [{'OK' if ok else 'FAIL'}] login admin -> {status}")
    admin_token = json.loads(data)["token"] if ok else None

    # 2. Login lucas (mot de passe court, doit passer)
    status, data = req("POST", "/login", {"login": "lucas", "mot_de_passe": "azerty"})
    ok = status == 200
    print(f"  [{'OK' if ok else 'FAIL'}] login lucas -> {status}")
    lucas_token = json.loads(data)["token"] if ok else None

    # 3. Login marie
    status, data = req("POST", "/login", {"login": "marie", "mot_de_passe": "marie2024"})
    ok = status == 200
    print(f"  [{'OK' if ok else 'FAIL'}] login marie -> {status}")
    marie_token = json.loads(data)["token"] if ok else None

    print()

    # 4. GET /clients sans token -> 401
    test("clients sans token", "GET", "/clients", 401)

    # 5. GET /clients avec token admin -> 200
    test("clients avec token admin", "GET", "/clients", 200, token=admin_token)

    # 6. DELETE /clients/1 avec token lucas (lecteur) -> 403
    test("delete client avec token lucas", "DELETE", "/clients/1", 403, token=lucas_token)

    # 7. DELETE /clients/1 avec token marie (gestionnaire) -> 403
    test("delete client avec token marie", "DELETE", "/clients/1", 403, token=marie_token)

    # 8. POST /inscription avec token marie (gestionnaire) -> 403
    test("inscription avec token marie", "POST", "/inscription", 403,
         body={"login": "nouveau", "mot_de_passe": "nouveau123", "role": "lecteur"},
         token=marie_token)

    # 9. POST /inscription avec token admin -> 201
    test("inscription avec token admin", "POST", "/inscription", 201,
         body={"login": "test_user", "mot_de_passe": "testuser123", "role": "lecteur"},
         token=admin_token)

    # 10. Token falsifiÃ© -> 401
    test("token falsifie", "GET", "/clients", 401, token="abc123")

    # 11. GET /utilisateurs avec token admin -> 200 (et sans mot de passe)
    status, data = req("GET", "/utilisateurs", token=admin_token)
    ok = status == 200
    body = json.loads(data) if ok else []
    has_pwd = any("mot_de_passe" in u for u in body)
    print(f"  [{'OK' if ok and not has_pwd else 'FAIL'}] GET /utilisateurs avec admin -> {status} (mot de passe absent: {not has_pwd})")

    print("\n=== Tests terminÃ©s ===")


if __name__ == "__main__":
    main()

