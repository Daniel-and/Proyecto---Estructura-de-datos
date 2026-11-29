import platform
import shutil
import subprocess

from pathlib import Path

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from routes.reservas_routes import reservas_bp
from routes.dashboard_routes import dashboard_bp
from routes.management_routes import management_bp
from config import configuracion_servidor


def liberar_puerto_backend(puerto):
    """
    Libera el puerto en Unix si existe fuser.

    En Windows no se ejecutan comandos Linux; si el puerto está ocupado,
    Flask muestra el error real del sistema.
    """
    if platform.system() == "Windows":
        return

    fuser = shutil.which("fuser")
    if not fuser:
        return

    try:
        subprocess.run(
            [fuser, "-k", f"{puerto}/tcp"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=5,
        )
    except Exception as error:
        print("Aviso al liberar el puerto:", error)


def crear_app():
    frontend_dir = Path(__file__).resolve().parents[1] / "Frontend"
    app = Flask(__name__, static_folder=str(frontend_dir), static_url_path="")

    app.config["JSON_SORT_KEYS"] = False

    # Permitir comunicación entre frontend y backend.
    CORS(app)

    # Registrar los módulos originales de rutas.
    app.register_blueprint(reservas_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(management_bp)

    # Servir el frontend desde Flask evita que index.html se abra como file://
    # y hace que las peticiones /api/* utilicen siempre el mismo origen.
    @app.get("/")
    def frontend_index():
        return send_from_directory(frontend_dir, "index.html")

    @app.get("/<path:filename>")
    def frontend_files(filename):
        if filename.startswith("api/"):
            return jsonify({"error": "Ruta API no encontrada."}), 404
        return send_from_directory(frontend_dir, filename)

    # Comprobar funcionamiento del backend.
    @app.route("/api/health", methods=["GET"])
    def health_check():
        return jsonify({
            "status": "ok",
            "mensaje": "Backend de Qhapaq Travel funcionando.",
            "version": "v20-integrado"
        }), 200

    # Diagnóstico de todas las rutas API registradas.
    @app.route("/api/diagnostico/rutas", methods=["GET"])
    def diagnostico_rutas():

        rutas = sorted(
            rule.rule
            for rule in app.url_map.iter_rules()
            if rule.rule.startswith("/api/")
        )

        necesarias = [
            "/api/dashboard",
            "/api/usuarios",
            "/api/administracion/resumen",
            "/api/auth/login",
        ]

        faltantes = [
            ruta for ruta in necesarias
            if ruta not in rutas
        ]

        return jsonify({
            "version": "v20-integrado",
            "total_rutas": len(rutas),
            "rutas": rutas,
            "faltantes": faltantes,
            "estado": "completo" if not faltantes else "incompleto"
        }), 200

    return app


# Crear la aplicación Flask.
app = crear_app()


if __name__ == "__main__":
    servidor = configuracion_servidor()
    liberar_puerto_backend(servidor["port"])

    print("=" * 55)
    print("       QHAPAQ TRAVEL V20 - BACKEND")
    print("=" * 55)

    print(f"Iniciando API en {servidor['host']}:{servidor['port']}...\n")

    for rule in sorted(
        app.url_map.iter_rules(),
        key=lambda item: item.rule
    ):
        if rule.rule.startswith("/api/"):
            print(
                "RUTA API:",
                rule.rule,
                sorted(rule.methods)
            )

    print("\nBackend iniciado correctamente.")
    if servidor["host"] == "127.0.0.1":
        print(f"Dirección local: http://127.0.0.1:{servidor['port']}")
    else:
        print(f"Servidor accesible en el puerto {servidor['port']} mediante el entorno anfitrión")
    print("=" * 55)

    app.run(
        host=servidor["host"],
        port=servidor["port"],
        debug=False,
        use_reloader=False,
        threaded=True
    )
