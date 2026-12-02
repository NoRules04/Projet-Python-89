"""Validation des données d'un trajet, partagée par l'API (JSON) et le formulaire (HTML)."""
from datetime import datetime

from modeles import Station
from outils import TYPES_VELO


def _entier(valeur):
    """Convertit en int si possible (accepte "12" venant d'un formulaire), sinon None."""
    if isinstance(valeur, bool):
        return None
    if isinstance(valeur, int):
        return valeur
    if isinstance(valeur, str):
        try:
            return int(valeur.strip())
        except ValueError:
            return None
    return None


def _normaliser_date(texte):
    """Accepte "2026-12-02 09:30:00" et "2026-12-02T09:30" (champ datetime-local)."""
    texte = texte.strip().replace("T", " ")
    if len(texte) == 16:
        texte += ":00"
    datetime.strptime(texte, "%Y-%m-%d %H:%M:%S")      # lève ValueError si le format est faux
    return texte




def valider_trajet(donnees, session):
    """Valide un trajet. Renvoie (valeurs, erreurs)."""
    valeurs = {}
    erreurs = []

    # 1. Departure station
    station_depart = _entier(donnees.get("station_depart"))

    if station_depart is None:
        erreurs.append("station_depart doit être un entier")
    elif session.get(Station, station_depart) is None:
        erreurs.append("Station de départ introuvable")

    # 2. Arrival station
    station_arrivee = _entier(donnees.get("station_arrivee"))

    if station_arrivee is None:
        erreurs.append("station_arrivee doit être un entier")
    elif session.get(Station, station_arrivee) is None:
        erreurs.append("Station d'arrivée introuvable")

    # 3. Stations must be different
    if (station_depart is not None
            and station_arrivee is not None
            and station_depart == station_arrivee):
        erreurs.append("Les stations doivent être différentes")

    # 4. Bicycle type
    type_velo = donnees.get("type_velo")

    if type_velo not in TYPES_VELO:
        erreurs.append("type_velo invalide")
    else:
        valeurs["type_velo"] = type_velo

    # 5. Duration
    duree_min = _entier(donnees.get("duree_min"))

    if duree_min is None or not 1 <= duree_min <= 240:
        erreurs.append("duree_min doit être entre 1 et 240")
    else:
        valeurs["duree_min"] = duree_min

    # 6. Optional date
    debut = donnees.get("debut")

    if debut:
        try:
            valeurs["debut"] = _normaliser_date(debut)
        except (ValueError, AttributeError):
            erreurs.append(
                "debut doit respecter le format AAAA-MM-JJ HH:MM:SS"
            )
    else:
        valeurs["debut"] = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    # 7. Add station IDs
    if station_depart is not None:
        valeurs["station_depart"] = station_depart

    if station_arrivee is not None:
        valeurs["station_arrivee"] = station_arrivee

    return valeurs, erreurs


