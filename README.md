# Parkings et vélos à Montpellier

SAE 1.5 « Traiter des données », BUT Réseaux et Télécommunications, IUT de Béziers.

Étude de l'occupation des parkings voiture, des stations vélo et du relais voiture / vélo à Montpellier, de décembre 2025 à novembre 2026.

## Programmes

1. `1_collecter.py` : télécharge un an de données, heure par heure, dans `donnees/brutes/`
2. `2_releve_direct.py` : relève l'état actuel des parkings et des vélos, dans `donnees/direct/`
3. `3_nettoyer.py` : retire les mesures impossibles et calcule les taux d'occupation, dans `donnees/propres/`

## Lancer

```
pip install -r requirements.txt
python 3_nettoyer.py
```

## Source des données

Montpellier Méditerranée Métropole, https://portail-api.montpellier.fr/, licence ODbL.
