"""
SAE 1.5 - Etape 3a : nettoyer les donnees

Ce programme relit les fichiers bruts de l'etape 1, retire les mesures
impossibles, calcule le taux d'occupation et passe les heures a l'heure
francaise. Il ecrit aussi un bilan : ce qui a ete garde ou retire, lieu par lieu.

Lancer : python 3_nettoyer.py
"""

import csv
import glob
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

# --- Reglages ---------------------------------------------------------------

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "donnees")
PARIS = ZoneInfo("Europe/Paris")
HEURES_DANS_L_ANNEE = 365 * 24          # de decembre 2025 a novembre 2026

# depassement : un compteur peut depasser un peu le total (il derive). Jusqu'a
#               cette limite on ramene au total, au-dela la mesure est jetee.
# gel         : nombre d'heures de suite avec exactement la meme valeur a partir
#               duquel on considere le capteur bloque. Une petite station velo peut
#               vraiment rester plusieurs jours sans bouger, un parking non.
REGLES = {
    "parkings": {"depassement": 1.10, "gel": 24},
    "velos": {"depassement": 1.25, "gel": 7 * 24},
}

# Totaux faux dans l'API, corriges a la main
TOTAUX_CORRIGES = {
    ("velos", "014"): 16,               # Beaux-Arts : l'API dit 1, on y voit jusqu'a 16 velos
}


# --- Fonctions --------------------------------------------------------------

def lire_csv(chemin):
    """Renvoie les lignes d'un fichier CSV, chaque ligne est un dictionnaire."""
    with open(chemin, encoding="utf-8") as fichier:
        return list(csv.DictReader(fichier))


def ecrire_csv(nom_fichier, entete, lignes):
    """Ecrit des lignes dans un fichier CSV."""
    with open(os.path.join(DOSSIER, "propres", nom_fichier), "w", newline="", encoding="utf-8") as fichier:
        sortie = csv.writer(fichier)
        sortie.writerow(entete)
        sortie.writerows(lignes)


def lire_mesures(nom):
    """Lit tous les mois d'un type et range les mesures par lieu, dans l'ordre du temps."""
    mesures = {}
    for chemin in sorted(glob.glob(os.path.join(DOSSIER, "brutes", nom + "-*.csv"))):
        for ligne in lire_csv(chemin):
            mesures.setdefault(ligne["id"], []).append(ligne)
    return mesures


def reperer_gel(lignes, duree_limite):
    """Renvoie les positions des mesures ou le capteur semble bloque."""
    bloquees = set()
    debut = 0
    for i in range(1, len(lignes) + 1):
        # la serie continue si la valeur n'a pas bouge du tout depuis le debut de la serie
        continue_serie = (i < len(lignes)
                          and lignes[i]["mini"] == lignes[i]["maxi"] == lignes[debut]["mini"]
                          and lignes[debut]["mini"] == lignes[debut]["maxi"])
        if not continue_serie:
            if i - debut >= duree_limite:
                bloquees.update(range(debut, i))
            debut = i
    return bloquees


def nettoyer(nom):
    """Nettoie un type de lieu et ecrit le fichier propre. Renvoie le bilan."""
    regles = REGLES[nom]
    propres, bilan = [], []
    mesures = lire_mesures(nom)

    for lieu in lire_csv(os.path.join(DOSSIER, "lieux-%s.csv" % nom)):
        lignes = mesures.get(lieu["id"])
        if not lignes:                   # lieu sans compteur
            continue
        total = TOTAUX_CORRIGES.get((nom, lieu["id"])) or float(lieu["total"])
        bloquees = reperer_gel(lignes, regles["gel"])
        trop_grandes = gardees = 0

        for i, ligne in enumerate(lignes):
            if float(ligne["maxi"]) > total * regles["depassement"]:
                trop_grandes += 1
                continue
            if i in bloquees:
                continue
            disponible = min(float(ligne["moyenne"]), total)
            if nom == "parkings":        # parking : occupe = places qui ne sont pas libres
                taux = 100 * (total - disponible) / total
            else:                        # velo : occupe = places qui contiennent un velo
                taux = 100 * disponible / total
            heure = datetime.strptime(ligne["heure_utc"], "%Y-%m-%dT%H:%M:%SZ")
            heure = heure.replace(tzinfo=timezone.utc).astimezone(PARIS)
            propres.append([lieu["id"], heure.strftime("%Y-%m-%d %H:%M"), round(disponible, 2), round(taux, 1)])
            gardees += 1

        # une mesure a la fois trop grande et bloquee est comptee dans "trop grandes"
        figees = len(lignes) - trop_grandes - gardees
        bilan.append([nom, lieu["id"], lieu["nom"], int(total), len(lignes), trop_grandes, figees,
                      gardees, round(100 * gardees / HEURES_DANS_L_ANNEE)])

    ecrire_csv(nom + ".csv", ["id", "heure", "disponible", "taux"], propres)
    return bilan


# --- Programme principal ----------------------------------------------------

if __name__ == "__main__":
    os.makedirs(os.path.join(DOSSIER, "propres"), exist_ok=True)
    bilan = []
    for nom in REGLES:
        lignes = nettoyer(nom)
        recues = sum(ligne[4] for ligne in lignes)
        gardees = sum(ligne[7] for ligne in lignes)
        print(nom, ":", len(lignes), "lieux,", recues, "mesures recues,", gardees, "gardees,",
              "%.1f %% retirees" % (100 * (recues - gardees) / recues))
        bilan += lignes
    ecrire_csv("bilan.csv", ["type", "id", "nom", "total", "recues", "trop_grandes", "figees",
                             "gardees", "couverture_annee_pct"], bilan)
