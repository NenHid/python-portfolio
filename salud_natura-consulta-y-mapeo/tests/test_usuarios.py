def test_registrar_usuario_valido(client):
    r = client.post("/api/usuarios", json={
        "nombre_completo": "Cliente Test",
        "celular": "5491100000000",
        "email": "cliente.test@example.com",
        "direccion_completa": "Av. Los Andes 456, Posadas, Misiones, Argentina",
        "ciudad_prov_pais": "Posadas, Misiones, Argentina",
    })
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_registrar_usuario_malicioso(client):
    r = client.post("/api/usuarios", json={
        "nombre_completo": "Hacker",
        "email": "' OR 1=1 --",
    })
    assert r.status_code == 403