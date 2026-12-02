"""Les pages HTML de RoueLibre (Blueprint à la racine)."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy import func, select

from db import get_session
from modeles import Station, Trajet
from outils import TYPES_VELO
from validation import valider_trajet

bp = Blueprint("pages", __name__)

PAR_PAGE = 20


@bp.get("/")
def accueil():
    """Page d'accueil."""
    # TODO 1b : Pour l'instant, retournez simplement du HTML avec le mot RoueLibre dans un <h1>. À l'étape 4, vous passerez à render_template("accueil.html", nb_stations=..., nb_trajets=...).
    session = get_session()
    nb_stations = session.scalar(select(func.count()).select_from(Station))
    nb_trajets = session.scalar(select(func.count()).select_from(Trajet))
    return render_template("accueil.html", nb_stations=nb_stations, nb_trajets=nb_trajets)


@bp.get("/stations")
def liste_stations():
    """Liste des stations, filtrable par arrondissement."""
    # TODO 4a : Lisez ?arrondissement (type=int), filtrez si besoin, triez par nom, puis render_template("stations.html", stations=..., arrondissements=..., choisi=...). La liste des arrondissements : select(Station.arrondissement).distinct().
    session = get_session()
    choisi = request.args.get("arrondissement", type=int)

    requete = select(Station).order_by(Station.nom)
    if choisi is not None:
        requete = requete.where(Station.arrondissement == choisi)
    stations = session.scalars(requete).all()

    arrondissements = session.scalars(
        select(Station.arrondissement).distinct().order_by(Station.arrondissement)
    ).all()

    return render_template("stations.html", stations=stations,
                           arrondissements=arrondissements, choisi=choisi)


@bp.get("/stations/<int:id>")
def detail_station(id):
    """Détail d'une station."""
    # TODO 4b : session.get ; None : abort(404). Calculez departs, arrivees et les 10 derniers départs (derniers), puis render_template("station.html", station=..., departs=..., arrivees=..., derniers=...).
    session = get_session()
    station = session.get(Station, id)
    if station is None:
        abort(404)

    departs = session.scalar(
        select(func.count()).select_from(Trajet).where(Trajet.station_depart == id)
    )
    arrivees = session.scalar(
        select(func.count()).select_from(Trajet).where(Trajet.station_arrivee == id)
    )
    derniers = session.scalars(
        select(Trajet)
        .where(Trajet.station_depart == id)
        .order_by(Trajet.debut.desc())
        .limit(10)
    ).all()

    return render_template("station.html", station=station,
                           departs=departs, arrivees=arrivees, derniers=derniers)


@bp.get("/trajets")
def liste_trajets():
    """Liste paginée des trajets (20 par page, du plus récent au plus ancien)."""
    # TODO 4c : Page courante : request.args.get("page", 1, type=int) (jamais en dessous de 1, jamais au-dessus de la dernière). 20 trajets par page, du plus récent au plus ancien, filtre facultatif type_velo. render_template("trajets.html", trajets=..., page=..., nb_pages=..., total=..., type_velo=..., types=TYPES_VELO).
    session = get_session()
    type_velo = request.args.get("type_velo")
    if type_velo not in TYPES_VELO:
        type_velo = None

    requete = select(Trajet)
    if type_velo is not None:
        requete = requete.where(Trajet.type_velo == type_velo)

    total = session.scalar(select(func.count()).select_from(requete.subquery()))
    nb_pages = max(1, (total + PAR_PAGE - 1) // PAR_PAGE)

    page = request.args.get("page", 1, type=int)
    page = min(max(page, 1), nb_pages)

    trajets = session.scalars(
        requete.order_by(Trajet.debut.desc())
        .offset((page - 1) * PAR_PAGE)
        .limit(PAR_PAGE)
    ).all()

    return render_template("trajets.html", trajets=trajets, page=page,
                           nb_pages=nb_pages, total=total,
                           type_velo=type_velo, types=TYPES_VELO)



@bp.route("/trajets/nouveau", methods=["GET", "POST"])
def nouveau_trajet():
    """Formulaire de création d'un trajet."""
    session = get_session()

    stations = session.scalars(
        select(Station).order_by(Station.nom)
    ).all()

    if request.method == "GET":
        return render_template(
            "trajet_form.html",
            stations=stations,
            types=TYPES_VELO,
            erreurs=[],
            saisie={}
        )

    saisie = request.form.to_dict()

    valeurs, erreurs = valider_trajet(saisie, session)

    if erreurs:
        return render_template(
            "trajet_form.html",
            stations=stations,
            types=TYPES_VELO,
            erreurs=erreurs,
            saisie=saisie
        ), 422

    trajet = Trajet(**valeurs)
    session.add(trajet)
    session.commit()

    flash(f"Trajet n°{trajet.id} créé")

    return redirect(url_for("pages.liste_trajets"))



@bp.get("/tableau-de-bord")
def tableau_de_bord():
    """Tableau de bord (graphiques Chart.js alimentés par l'API)."""
    return render_template("tableau_de_bord.html")