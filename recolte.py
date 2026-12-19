import csv
import os
import time

import requests

URL = "https://portail-api-data.montpellier.fr/ngsi-ld/v1/entities"
PAUSE = 600             # 10 minutes entre deux releves
NB_RELEVES = 33         # environ 5 h 30, GitHub coupe au bout de 6 h
FIN = "2027-01-05"      # on s'arrete apres le 4 janvier


def relever(nom, type_lieu, libre, total):
    reponse = requests.get(URL, params={"type": type_lieu, "limit": 1000}, timeout=60)
    reponse.raise_for_status()
    jour = time.strftime("%Y-%m-%d")
    heure = time.strftime("%H:%M")

    fichier = "donnees/" + nom + "-" + jour + ".csv"
    nouveau = not os.path.exists(fichier)
    with open(fichier, "a", newline="") as f:
        sortie = csv.writer(f)
        if nouveau:
            sortie.writerow(["date", "heure", "id", "disponible", "total", "mesure_utc"])
        for lieu in reponse.json():
            if libre in lieu:
                places = lieu.get(total, {}).get("value", "")
                mesure = lieu[libre].get("observedAt", "")
                sortie.writerow([jour, heure, lieu["id"].split(":")[-1], lieu[libre]["value"], places, mesure])
    print(jour, heure, nom, "ok", flush=True)


def envoyer():
    os.system("git add donnees")
    os.system("git commit -q -m 'releve " + time.strftime("%d/%m %H:%M") + "'")
    os.system("git pull -q --rebase && git push -q")


os.makedirs("donnees", exist_ok=True)

for i in range(NB_RELEVES):
    if time.strftime("%Y-%m-%d") >= FIN:
        print("Vacances finies")
        break
    try:
        relever("parkings", "OffStreetParking", "availableSpotNumber", "totalSpotNumber")
        relever("velos", "BikeHireDockingStation", "availableBikeNumber", "totalSlotNumber")
    except Exception as erreur:
        print("releve rate :", erreur, flush=True)
    envoyer()
    if i < NB_RELEVES - 1:
        time.sleep(PAUSE)
