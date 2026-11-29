
from flask import Blueprint, jsonify, request

from repositories.destino_repository import destino_repository
from repositories.json_repository import JSONRepository
from routes.management_routes import auth_required

paquetes_repository = JSONRepository("paquetes.json")

reservas_bp = Blueprint("reservas", __name__)


@reservas_bp.route("/api/reservas", methods=["POST"])
@auth_required()
def crear_reserva():
    from services.reserva_service import reserva_service
    from services.destino_service import obtener_destinos

    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({
            "error": "Debes enviar datos JSON válidos."
        }), 400

    id_destino = datos.get("id_destino")
    usuario = request.current_user
    cliente = usuario.get("nombre")
    correo = usuario.get("correo")
    es_vip = bool(datos.get("es_vip", False))
    telefono = datos.get("telefono")
    fecha_viaje = datos.get("fecha_viaje")
    viajeros = datos.get("viajeros", 1)
    id_paquete = datos.get("id_paquete")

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

    if not isinstance(correo, str) or "@" not in correo or "." not in correo.split("@")[-1]:
        return jsonify({"error": "Ingresa un correo electrónico válido."}), 400

    if not isinstance(telefono, str) or not __import__("re").fullmatch(r"9[0-9]{8}", telefono.strip()):
        return jsonify({"error": "Ingresa un celular peruano válido de 9 dígitos que empiece por 9."}), 400

    if not isinstance(fecha_viaje, str) or not fecha_viaje.strip():
        return jsonify({"error": "Selecciona una fecha de viaje."}), 400

    if not isinstance(viajeros, int) or isinstance(viajeros, bool) or not 1 <= viajeros <= 20:
        return jsonify({"error": "La cantidad de viajeros debe estar entre 1 y 20."}), 400

    destinos = obtener_destinos()

    if id_destino not in destinos:
        return jsonify({
            "error": "Destino no encontrado."
        }), 404

    destino = destinos[id_destino]

    paquetes = paquetes_repository.all()
    paquete = next((p for p in paquetes if p.get("id") == id_paquete and p.get("id_destino") == id_destino and p.get("estado") == "activo"), None)
    if not paquete:
        return jsonify({"error": "Selecciona un paquete activo para este destino."}), 400
    if not (paquete.get("fecha_inicio") <= fecha_viaje <= paquete.get("fecha_fin")):
        return jsonify({"error": "La fecha seleccionada no pertenece al periodo del paquete."}), 400

    # Si hay cupos tanto en el destino como en el paquete, confirmar la reserva.
    if destino["disponibles"] >= viajeros and int(paquete.get("disponibles", 0)) >= viajeros and destino.get("estado", "Disponible") != "Inactivo":
        reserva = reserva_service.crear_reserva(
            cliente.strip(),
            destino["nombre"],
            viajeros=viajeros,
            correo=correo.strip(),
            telefono=telefono.strip(),
            fecha_viaje=fecha_viaje
        )

        reserva["id_usuario"] = usuario.get("id")
        reserva["id_paquete"] = paquete.get("id")
        reserva["paquete"] = paquete.get("nombre")
        reserva["correo"] = correo
        reserva["telefono"] = telefono.strip()
        from repositories.reserva_repository import reserva_repository
        reserva_repository.guardar_todas(reserva_service.listar_reservas())

        destino["disponibles"] -= viajeros
        paquete["disponibles"] = int(paquete.get("disponibles", 0)) - viajeros
        paquetes_repository.save(paquetes)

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
        prioridad,
        correo=correo.strip(),
        telefono=telefono.strip(),
        fecha_viaje=fecha_viaje,
        viajeros=viajeros
    )
    solicitud["id_usuario"] = usuario.get("id")
    solicitud["correo"] = correo

    return jsonify({
        "status": "espera",
        "mensaje": (
            f"Sin cupos en {destino['nombre']}. "
            f"{cliente.strip()} fue añadido a la lista de espera."
        ),
        "solicitud": solicitud
    }), 200
