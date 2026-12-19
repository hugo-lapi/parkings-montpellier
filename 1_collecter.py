"""
SAE 1.5 - Etape 1 : collecter les donnees

Ce programme demande au site de donnees ouvertes de Montpellier l'occupation
des parkings voiture et des stations velo, heure par heure, sur un an.
Il range les reponses dans des fichiers CSV (un fichier par mois).

Lancer : python 1_collecter.py
"""

import csv
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import requests

# --- Reglages ---------------------------------------------------------------

ADRESSE = "https://portail-api-data.montpellier.fr/ngsi-ld/v1"
DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "donnees")

# Periode etudiee : de decembre 2025 a novembre 2026
MOIS = ["2025-12"] + ["2026-%02d" % numero for numero in range(1, 12)]

# Un mois entier de velos est trop lourd pour le site (erreur 500) :
# on demande 3 jours a la fois, avec 3 demandes en parallele.
JOURS_PAR_DEMANDE = 3
DEMANDES_EN_PARALLELE = 3

# Pour chaque type de lieu : son nom dans l'API, la mesure voulue,
# et le champ qui donne le nombre total de places
SOURCES = {
    "parkings": ("OffStreetParking", "availableSpotNumber", "totalSpotNumber"),
    "velos": ("BikeHireDockingStation", "availableBikeNumber", "totalSlotNumber"),
}


# --- Fonctions --------------------------------------------------------------

def demander(chemin, parametres):
    """Envoie une requete HTTP et renvoie la reponse JSON. 3 essais maximum."""
    for essai in range(1, 4):
        try:
            reponse = requests.get(ADRESSE + chemin, params=parametres, timeout=90)
            reponse.raise_for_status()      # declenche une erreur si le code n'est pas 200
            return reponse.json()
        except (requests.RequestException, ValueError) as erreur:
            print("   essai", essai, "rate :", erreur)
            time.sleep(5 * essai)
    raise SystemExit("Le site ne repond pas, relancer plus tard.")


def decouper_mois(mois):
    """Coupe un mois en morceaux de 3 jours : liste de couples (debut, fin)."""
    debut = datetime.strptime(mois + "-01", "%Y-%m-%d")
    fin_du_mois = (debut + timedelta(days=32)).replace(day=1)
    morceaux = []
    while debut < fin_du_mois:
        fin = min(debut + timedelta(days=JOURS_PAR_DEMANDE), fin_du_mois)
        morceaux.append((debut, fin))
        debut = fin
    return morceaux


def enregistrer(nom_fichier, entete, lignes):
    """Ecrit des lignes dans un fichier CSV."""
    with open(os.path.join(DOSSIER, nom_fichier), "w", newline="", encoding="utf-8") as fichier:
        sortie = csv.writer(fichier)
        sortie.writerow(entete)
        sortie.writerows(lignes)


def collecter_lieux(nom, type_api, champ_total):
    """Liste des lieux : identifiant, nom, nombre de places, position."""
    lignes = []
    for lieu in demander("/entities", {"type": type_api, "limit": 1000}):
        if "name" in lieu:
            titre = lieu["name"]["value"]
        else:                                # les stations velo n'ont qu'une adresse
            titre = lieu["address"]["value"]["streetAddress"]
        total = lieu.get(champ_total, {}).get("value", "")
        longitude, latitude = lieu["location"]["value"]["coordinates"][:2]
        lignes.append([lieu["id"].split(":")[-1], titre, total, latitude, longitude])
    lignes.sort()
    enregistrer("lieux-%s.csv" % nom, ["id", "nom", "total", "latitude", "longitude"], lignes)
    print(nom, ":", len(lignes), "lieux")


def collecter_morceau(type_api, mesure, debut, fin):
    """Moyenne, minimum et maximum de chaque heure entre debut et fin."""
    reponse = demander("/temporal/entities", {
        "type": type_api,
        "attrs": mesure,
        "timerel": "between",
        "timeAt": debut.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "endTimeAt": fin.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "format": "aggregatedValues",        # le site calcule lui-meme les moyennes
        "aggrMethods": "avg,min,max,totalCount",
        "aggrPeriodDuration": "PT1H",        # PT1H = une periode de 1 heure
        "limit": 1000,
    })
    lignes = []
    for lieu in reponse:
        identifiant = lieu["id"].split(":")[-1]
        valeurs = lieu.get(mesure, {})
        # Chaque liste contient des triplets [valeur, debut, fin]
        for moyenne, mini, maxi, nombre in zip(valeurs.get("avg", []), valeurs.get("min", []),
                                               valeurs.get("max", []), valeurs.get("totalCount", [])):
            lignes.append([identifiant, moyenne[1], round(moyenne[0], 2), mini[0], maxi[0], nombre[0]])
    return lignes


def collecter_mois(nom, type_api, mesure, mois):
    """Collecte un mois complet et l'enregistre dans un fichier."""
    nom_fichier = "brutes/%s-%s.csv" % (nom, mois)
    if os.path.exists(os.path.join(DOSSIER, nom_fichier)):
        print(nom, mois, ": deja la")        # pas de requete inutile
        return

    with ThreadPoolExecutor(DEMANDES_EN_PARALLELE) as equipe:
        demandes = [equipe.submit(collecter_morceau, type_api, mesure, debut, fin)
                    for debut, fin in decouper_mois(mois)]
        lignes = []
        for demande in demandes:
            lignes += demande.result()

    lignes.sort()
    enregistrer(nom_fichier, ["id", "heure_utc", "moyenne", "mini", "maxi", "nb_mesures"], lignes)
    print(nom, mois, ":", len(lignes), "lignes")


# --- Programme principal ----------------------------------------------------

if __name__ == "__main__":
    os.makedirs(os.path.join(DOSSIER, "brutes"), exist_ok=True)
    for nom, (type_api, mesure, champ_total) in SOURCES.items():
        collecter_lieux(nom, type_api, champ_total)
        for mois in MOIS:
            collecter_mois(nom, type_api, mesure, mois)
            time.sleep(1)                    # on menage le serveur
    print("Collecte terminee")
