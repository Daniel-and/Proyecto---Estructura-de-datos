
from flask import Flask, jsonify
from flask_cors import CORS

from routes.reservas_routes import reservas_bp
from routes.dashboard_routes import dashboard_bp


def crear_app():
    app = Flask(__name__)
    CORS(app)

    app.register_blueprint(reservas_bp)
    app.register_blueprint(dashboard_bp)

    @app.route("/api/health", methods=["GET"])
    def health_check():
        return jsonify({
            "status": "ok",
            "mensaje": "Backend de Qhapaq Travel funcionando."
        })

    return app


app = crear_app()

# QHAPAQ_FRONTEND_ROUTE: servir la interfaz web desde Flask
from pathlib import Path as _Path
from flask import send_from_directory as _send_from_directory

_FRONTEND_DIR = _Path(__file__).resolve().parent.parent / "Frontend"

@app.route("/", defaults={"filename": "index.html"})
@app.route("/<path:filename>")
def servir_frontend_qhapaq(filename):
    return _send_from_directory(_FRONTEND_DIR, filename)



if __name__ == "__main__":
    app.run(debug=True, port=5000)
