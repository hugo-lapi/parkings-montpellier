"""
SAE 1.5 - Etape 2 : relever l'occupation en direct pendant les vacances de Noel

Ce programme demande au site de donnees ouvertes de Montpellier l'etat actuel
des parkings et des stations velo, puis ajoute une ligne par lieu dans le
fichier CSV du jour. GitHub Actions le lance tout seul toutes les 10 minutes
(reglage dans .github/workflows/releve.yml).

Lancer a la main : python 2_releve_direct.py
"""

import csv
import os
import time
from datetime import datetime, timezone

import requests

# --- Reglages ---------------------------------------------------------------

ADRESSE = "https://portail-api-data.montpellier.fr/ngsi-ld/v1/entities"
DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "donnees", "direct")

# Pour chaque type de lieu : son nom dans l'API, la mesure voulue,
# et le champ qui donne le nombre total de places
SOURCES = {
    "parkings": ("OffStreetParking", "availableSpotNumber", "totalSpotNumber"),
    "velos": ("BikeHireDockingStation", "availableBikeNumber", "totalSlotNumber"),
}

ENTETE = ["releve_utc", "id", "disponible", "total", "etat", "mesure_utc"]


# --- Fonctions --------------------------------------------------------------

def demander(type_api):
    """Demande l'etat actuel de tous les lieux d'un type. 3 essais maximum."""
    for essai in range(1, 4):
        try:
            reponse = requests.get(ADRESSE, params={"type": type_api, "limit": 1000}, timeout=60)
            reponse.raise_for_status()      # declenche une erreur si le code n'est pas 200
            return reponse.json()
        except (requests.RequestException, ValueError) as erreur:
            print("   essai", essai, "rate :", erreur)
            time.sleep(5 * essai)
    raise SystemExit("Le site ne repond pas, le prochain releve reessaiera.")


def relever(nom, maintenant):
    """Ajoute l'etat de tous les lieux d'un type dans le fichier du jour."""
    type_api, mesure, champ_total = SOURCES[nom]
    lignes = []
    for lieu in demander(type_api):
        if mesure not in lieu:              # parking sans compteur : rien a relever
            continue
        lignes.append([
            maintenant.strftime("%Y-%m-%dT%H:%M:%SZ"),
            lieu["id"].split(":")[-1],
            lieu[mesure]["value"],
            lieu.get(champ_total, {}).get("value", ""),
            lieu.get("status", {}).get("value", ""),
            lieu[mesure].get("observedAt", ""),   # heure reelle de la mesure sur place
        ])
    lignes.sort()

    chemin = os.path.join(DOSSIER, "%s-%s.csv" % (nom, maintenant.strftime("%Y-%m-%d")))
    nouveau = not os.path.exists(chemin)
    with open(chemin, "a", newline="", encoding="utf-8") as fichier:
        sortie = csv.writer(fichier)
        if nouveau:
            sortie.writerow(ENTETE)
        sortie.writerows(lignes)
    print(nom, ":", len(lignes), "lieux releves")


# --- Programme principal ----------------------------------------------------

if __name__ == "__main__":
    os.makedirs(DOSSIER, exist_ok=True)
    maintenant = datetime.now(timezone.utc)
    for nom in SOURCES:
        relever(nom, maintenant)
