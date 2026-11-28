"""CORS : le navigateur demande la permission avec une requête OPTIONS."""

DEMANDE = {
    "Access-Control-Request-Method": "POST",
    "Access-Control-Request-Headers": "content-type,x-api-key",
}


def test_origine_autorisee_acceptee(client):
    r = client.options("/v1/predict", headers={"Origin": "http://localhost:5500", **DEMANDE})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5500"


def test_origine_inconnue_refusee(client):
    r = client.options("/v1/predict", headers={"Origin": "http://localhost:5501", **DEMANDE})
    assert r.status_code == 400
    assert "access-control-allow-origin" not in r.headers
