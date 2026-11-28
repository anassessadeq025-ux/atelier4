"""Tester pour casser : valeurs limites et entrées malformées.

Le projet contient 2 bugs volontaires dans les bornes. Vos tests doivent les trouver.
"""
import pytest

# (champ, valeur envoyée, code attendu) : on teste les DEUX côtés de chaque borne
CAS_LIMITES = [
    ("distance_km", 1, 200), ("distance_km", 0.9, 422),
    ("distance_km", 1000, 200), ("distance_km", 1001, 422),
    ("poids_kg", 0.1, 200), ("poids_kg", 0.09, 422),
    ("poids_kg", 3500, 200), ("poids_kg", 3501, 422),
    ("heure_depart", 0, 200), ("heure_depart", -1, 422),
    ("heure_depart", 23, 200), ("heure_depart", 24, 422),   # bug 1 : 24 était accepté
    ("pluie_mm", 0, 200), ("pluie_mm", -0.1, 422),
    ("pluie_mm", 100, 200), ("pluie_mm", 100.1, 422),
    ("trafic_index", 0, 200), ("trafic_index", -0.1, 422),
    ("trafic_index", 10, 200), ("trafic_index", 10.1, 422),
    ("nb_arrets", 0, 200), ("nb_arrets", -1, 422),          # bug 2 : -1 était accepté
    ("nb_arrets", 15, 200), ("nb_arrets", 16, 422),
    ("type_vehicule", "moto", 200), ("type_vehicule", "velo", 422),
    ("heure_depart", 11.5, 422),                             # un entier ne peut pas être décimal
]


@pytest.mark.parametrize("champ, valeur, attendu", CAS_LIMITES)
def test_valeurs_limites(client, headers_user, livraison_valide, champ, valeur, attendu):
    livraison_valide[champ] = valeur
    r = client.post("/v1/predict", json=livraison_valide, headers=headers_user)
    assert r.status_code == attendu, f"{champ}={valeur} : attendu {attendu}, obtenu {r.status_code}"


def test_json_invalide_refuse(client, headers_user):
    r = client.post("/v1/predict", content="{pas du json",
                    headers={**headers_user, "Content-Type": "application/json"})
    assert r.status_code == 422


def test_corps_vide_refuse(client, headers_user):
    assert client.post("/v1/predict", json={}, headers=headers_user).status_code == 422


def test_liste_au_lieu_d_un_objet_refuse(client, headers_user, livraison_valide):
    r = client.post("/v1/predict", json=[livraison_valide], headers=headers_user)
    assert r.status_code == 422


def test_vehicule_en_majuscules_refuse(client, headers_user, livraison_valide):
    livraison_valide["type_vehicule"] = "CAMION"
    r = client.post("/v1/predict", json=livraison_valide, headers=headers_user)
    assert r.status_code == 422


def test_valeur_nulle_refusee(client, headers_user, livraison_valide):
    livraison_valide["distance_km"] = None
    r = client.post("/v1/predict", json=livraison_valide, headers=headers_user)
    assert r.status_code == 422
