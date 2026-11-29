
from flask import Blueprint, jsonify, request

from repositories.destino_repository import destino_repository

reservas_bp = Blueprint("reservas", __name__)


@reservas_bp.route("/api/reservas", methods=["POST"])
def crear_reserva():
    from services.reserva_service import reserva_service
    from services.destino_service import obtener_destinos

    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({
            "error": "Debes enviar datos JSON válidos."
        }), 400

    id_destino = datos.get("id_destino")
    cliente = datos.get("cliente")
    es_vip = datos.get("es_vip", False)

    if not isinstance(cliente, str) or not cliente.strip():
        return jsonify({
            "error": "El nombre del cliente es obligatorio."
        }), 400

    if not isinstance(id_destino, str) or not id_destino.strip():
        return jsonify({
            "error": "Debes seleccionar un destino."
        }), 400

    if not isinstance(es_vip, bool):
        return jsonify({
            "error": "El campo es_vip debe ser verdadero o falso."
        }), 400

    destinos = obtener_destinos()

    if id_destino not in destinos:
        return jsonify({
            "error": "Destino no encontrado."
        }), 404

    destino = destinos[id_destino]

    # Si hay cupos, confirmar la reserva.
    if destino["disponibles"] > 0:
        reserva = reserva_service.crear_reserva(
            cliente.strip(),
            destino["nombre"]
        )

        destino["disponibles"] -= 1

        if destino["disponibles"] == 0:
            destino["estado"] = "Agotado"
        else:
            destino["estado"] = "Disponible"

        # Guardar siempre la disponibilidad actualizada.
        destino_repository.guardar(destinos)

        return jsonify({
            "status": "confirmada",
            "mensaje": (
                f"¡Reserva RES-{reserva['id'] + 1000} "
                f"confirmada para {cliente.strip()}!"
            ),
            "reserva": reserva
        }), 201

    # Si no hay cupos, registrar al cliente en la lista de espera.
    prioridad = 1 if es_vip else 2

    solicitud = reserva_service.agregar_lista_espera(
        cliente.strip(),
        destino["nombre"],
        prioridad
    )

    return jsonify({
        "status": "espera",
        "mensaje": (
            f"Sin cupos en {destino['nombre']}. "
            f"{cliente.strip()} fue añadido a la lista de espera."
        ),
        "solicitud": solicitud
    }), 200
