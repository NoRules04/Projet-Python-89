"""L'API JSON de RoueLibre (Blueprint monté sur /api)."""
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request, url_for
from sqlalchemy import Integer, cast, func, select

from db import get_session
from modeles import Station, Trajet
from outils import TYPES_VELO, erreur
from validation import valider_trajet

bp = Blueprint("api", __name__)


@bp.get("/sante")
def sante():
    """Vérifie que l'API répond."""
    # TODO 1a : Retournez un dictionnaire {"statut": "ok", "heure": <date et heure du moment>} (datetime.now().strftime). Flask le transforme en JSON.
    return {"statut": "ok", "heure": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}


@bp.get("/stations")
def liste_stations():
    """Liste des stations, filtrable par arrondissement."""
    # TODO 2a : Lisez ?arrondissement avec request.args.get(..., type=int), construisez un select(Station) (filtré si besoin) et retournez jsonify([s.en_dict() ...]).
    session = get_session()
    arrondissement = request.args.get("arrondissement", type=int)
    requete = select(Station).order_by(Station.id)
    if arrondissement is not None:
        requete = requete.where(Station.arrondissement == arrondissement)
    return jsonify([station.en_dict() for station in session.scalars(requete)])


@bp.get("/stations/<int:id>")
def detail_station(id):
    """Détail d'une station, avec son nombre de départs et d'arrivées."""
    session = get_session()
    station = session.get(Station, id)
    if station is None:
        return erreur(404, "Station introuvable")
    resultat = station.en_dict()
    resultat["nb_departs"] = session.scalar(
        select(func.count()).select_from(Trajet).where(Trajet.station_depart == id)
    )
    resultat["nb_arrivees"] = session.scalar(
        select(func.count()).select_from(Trajet).where(Trajet.station_arrivee == id)
    )
    return jsonify(resultat)


@bp.get("/trajets")
def liste_trajets():
    """Liste paginée des trajets (filtre : type_velo ; pagination : limit de 1 à 100, offset)."""
    # TODO 3a : Lisez limit (défaut 20, de 1 à 100), offset (>= 0) et type_velo (mécanique ou électrique). Paramètre invalide : return erreur(400, ...). Sinon jsonify(total=..., limit=..., offset=..., resultats=[...]). Le total tient compte du filtre.
    session = get_session()

    try:
        limit = int(request.args.get("limit", 20))
    except ValueError:
        return erreur(400, "Paramètre limit invalide")
    if limit < 1 or limit > 100:
        return erreur(400, "Paramètre limit invalide")

    try:
        offset = int(request.args.get("offset", 0))
    except ValueError:
        return erreur(400, "Paramètre offset invalide")
    if offset < 0:
        return erreur(400, "Paramètre offset invalide")

    type_velo = request.args.get("type_velo")
    if type_velo is not None and type_velo not in TYPES_VELO:
        return erreur(400, "Paramètre type_velo invalide")

    requete = select(Trajet)
    if type_velo is not None:
        requete = requete.where(Trajet.type_velo == type_velo)

    total = session.scalar(select(func.count()).select_from(requete.subquery()))
    page = session.scalars(requete.order_by(Trajet.id).offset(offset).limit(limit))

    return jsonify(
        total=total,
        limit=limit,
        offset=offset,
        resultats=[trajet.en_dict() for trajet in page],
    )


@bp.get("/trajets/<int:id>")
def detail_trajet(id):
    """Détail d'un trajet."""
    session = get_session()
    trajet = session.get(Trajet, id)
    if trajet is None:
        return erreur(404, "Trajet non trouvé")
    return jsonify(trajet.en_dict())




@bp.post("/trajets")
def creer_trajet():
    """Crée un trajet."""
    donnees = request.get_json(silent=True)

    if donnees is None:
        return erreur(400, "Corps JSON manquant ou invalide")

    session = get_session()

    valeurs, erreurs = valider_trajet(donnees, session)

    if erreurs:
        return erreur(422, "Données invalides", details=erreurs)

    trajet = Trajet(**valeurs)
    session.add(trajet)
    session.commit()

    return jsonify(trajet.en_dict()), 201, {
        "Location": url_for("api.detail_trajet", id=trajet.id)
    }



@bp.get("/stats/par-type")
def stats_par_type():
    """Nombre de trajets et durée moyenne par type de vélo."""

    session = get_session()

    requete = (
        select(
            Trajet.type_velo,
            func.count(Trajet.id).label("nb"),
            func.round(func.avg(Trajet.duree_min), 1).label("duree_moyenne")
        )
        .group_by(Trajet.type_velo)
    )

    resultats = session.execute(requete).all()

    return jsonify([
        {
            "type_velo": type_velo,
            "nb": nb,
            "duree_moyenne": float(duree_moyenne)
        }
        for type_velo, nb, duree_moyenne in resultats
    ])




@bp.get("/stats/par-heure")
def stats_par_heure():
    """Nombre de trajets par heure de départ."""

    session = get_session()

    heure = cast(
        func.strftime("%H", Trajet.debut),
        Integer
    )

    requete = (
        select(
            heure.label("heure"),
            func.count(Trajet.id).label("nb")
        )
        .group_by(heure)
        .order_by(heure)
    )

    resultats = session.execute(requete).all()

    return jsonify([
        {
            "heure": heure,
            "nb": nb
        }
        for heure, nb in resultats
    ])




@bp.get("/stats/top-stations")
def stats_top_stations():
    """Les stations les plus utilisées au départ (?n=5)."""

    session = get_session()

    n = request.args.get("n", 5, type=int)

    requete = (
        select(
            Station.nom,
            func.count(Trajet.id).label("nb_departs")
        )
        .join(Trajet, Trajet.station_depart == Station.id)
        .group_by(Station.id, Station.nom)
        .order_by(func.count(Trajet.id).desc(), Station.nom)
        .limit(n)
    )

    resultats = session.execute(requete).all()

    return jsonify([
        {
            "nom": nom,
            "nb_departs": nb_departs
        }
        for nom, nb_departs in resultats
    ])




@bp.get("")
def documentation():
    """Liste des routes de l'API, construite automatiquement à partir des docstrings."""

    routes = []

    for regle in current_app.url_map.iter_rules():

        # Keep only API routes
        if regle.rule.startswith("/api"):

            # Get the function associated with this route
            fonction = current_app.view_functions[regle.endpoint]

            # Get the first line of its docstring
            doc = fonction.__doc__ or ""
            description = doc.strip().splitlines()[0] if doc.strip() else ""

            # Remove HEAD and OPTIONS methods
            methodes = sorted(regle.methods - {"HEAD", "OPTIONS"})

            routes.append({
                "url": regle.rule,
                "methodes": methodes,
                "description": description
            })

    return jsonify(routes)
