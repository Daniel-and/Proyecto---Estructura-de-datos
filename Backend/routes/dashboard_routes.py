
from flask import Blueprint, jsonify

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/api/dashboard", methods=["GET"])
def get_dashboard():
    from services.destino_service import (
        listar_destinos,
        obtener_estadisticas_destinos
    )
    from services.reserva_service import reserva_service

    estadisticas = obtener_estadisticas_destinos()
    reservas = reserva_service.obtener_estadisticas()

    return jsonify({
        **estadisticas,
        "reservas_activas": reservas["total_reservas"],
        "solicitudes_en_espera": reservas["solicitudes_en_espera"],
        "clientes_registrados": 3291,
        "destinos": listar_destinos()
    })
