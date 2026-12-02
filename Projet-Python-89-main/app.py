"""Point d'entrée : l'application factory (la majeure partie est fournie)."""
from flask import Flask, jsonify, render_template, request

import db
from config import Config


def create_app(config=None):
    """Construit et configure l'application Flask."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)

    db.init_app(app)

    from api import bp as api_bp
    from pages import bp as pages_bp
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    enregistrer_erreurs(app)
    return app



def enregistrer_erreurs(app):
    """Gestionnaires d'erreurs : JSON pour /api, page HTML pour le reste."""

    def pour_api():
        return request.path.startswith("/api")

    # TODO 7a : Gestionnaires 404 et 405
    @app.errorhandler(404)
    @app.errorhandler(405)
    def gerer_erreur_http(e):
        code = e.code

        if pour_api():
            return jsonify(
                erreur=e.description,
                code=code
            ), code

        if code == 404:
            message = "Page introuvable (404)"
        else:
            message = "Méthode non autorisée (405)"

        return render_template("404.html", message=message), code

    # TODO 7b : Gestionnaire 500
    @app.errorhandler(500)
    def gerer_erreur_interne(e):
        app.logger.error(
            "Erreur interne du serveur",
            exc_info=e.original_exception
        )

        if pour_api():
            return jsonify(
                erreur="Erreur interne du serveur",
                code=500
            ), 500

        return render_template(
            "404.html",
            message="Erreur interne du serveur (500)"
        ), 500
