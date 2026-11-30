
from datetime import date

from flask import Blueprint, jsonify, request

from repositories.destino_repository import destino_repository
from repositories.json_repository import JSONRepository
from routes.management_routes import auth_required
from repositories.reserva_repository import reserva_repository
from services.payment_service import configuracion_pago, simular_pago

paquetes_repository = JSONRepository("paquetes.json")
pagos_repository = JSONRepository("pagos.json")

reservas_bp = Blueprint("reservas", __name__)


def guardar_reservas(reserva_service):
    reserva_repository.guardar_todas(reserva_service.listar_reservas())


def guardar_pago(payment_id, reserva_id, status, detail=None):
    rows = pagos_repository.all()
    current = next((p for p in rows if str(p.get("id")) == str(payment_id)), None)
    item = current or {"id": str(payment_id), "reserva_id": reserva_id}
    item.update({"estado": status, "proveedor": "simulacion_academica"})
    if detail:
        item["importe"] = detail.get("importe", detail.get("transaction_amount"))
        item["metodo"] = detail.get("metodo")
        item["metodo_nombre"] = detail.get("metodo_nombre")
        item["actualizado_en"] = detail.get("creado_en")
    if not current: rows.append(item)
    pagos_repository.save(rows)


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
    try:
        salida = date.fromisoformat(paquete.get("fecha_inicio", ""))
        retorno = date.fromisoformat(paquete.get("fecha_fin", ""))
        fecha_seleccionada = date.fromisoformat(fecha_viaje)
    except (TypeError, ValueError):
        return jsonify({"error": "El paquete tiene fechas inválidas."}), 400
    if retorno <= salida or salida < date.today():
        return jsonify({"error": "El paquete no tiene una salida vigente."}), 400
    if fecha_seleccionada != salida:
        return jsonify({"error": "Selecciona la fecha de salida publicada para este paquete."}), 400

    existente = next((r for r in reserva_service.listar_reservas()
        if r.get("id_usuario") == usuario.get("id")
        and r.get("id_paquete") == id_paquete
        and r.get("fecha_viaje") == fecha_viaje
        and r.get("estado") in ("pendiente_pago", "confirmada")), None)
    if existente:
        return jsonify({"status": existente.get("estado"), "mensaje": "Ya existe una reserva para este paquete y fecha.", "reserva": existente, "pago_configurado": True}), 200

    # Crear una solicitud pendiente. Los cupos solo se descuentan tras pago aprobado.
    if destino["disponibles"] >= viajeros and int(paquete.get("disponibles", 0)) >= viajeros and destino.get("estado", "Disponible") != "Inactivo":
        reserva = reserva_service.crear_reserva(
            cliente.strip(),
            destino["nombre"],
            viajeros=viajeros,
            correo=correo.strip(),
            telefono=telefono.strip(),
            fecha_viaje=fecha_viaje,
            estado="pendiente_pago"
        )

        reserva["id_usuario"] = usuario.get("id")
        reserva["id_paquete"] = paquete.get("id")
        reserva["paquete"] = paquete.get("nombre")
        reserva["correo"] = correo
        reserva["telefono"] = telefono.strip()
        reserva["id_destino"] = id_destino
        reserva["importe_total"] = round(float(paquete.get("precio_total", 0)) * viajeros, 2)
        reserva["pago_estado"] = "pendiente"
        reserva["cupos_descontados"] = False
        guardar_reservas(reserva_service)

        return jsonify({
            "status": "pendiente_pago",
            "mensaje": "Solicitud creada. Selecciona un método de pago para continuar.",
            "reserva": reserva,
            "pago_configurado": True,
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


def confirmar_reserva_pagada(reserva, pago):
    """Confirma una reserva aprobada y descuenta cupos una sola vez."""
    from services.reserva_service import reserva_service
    if reserva.get("cupos_descontados") or reserva.get("pago_estado") == "aprobado":
        return reserva

    paquetes = paquetes_repository.all()
    paquete = next((p for p in paquetes if p.get("id") == reserva.get("id_paquete")), None)
    from services.destino_service import obtener_destinos
    destinos = obtener_destinos()
    destino = destinos.get(reserva.get("id_destino"))
    viajeros = int(reserva.get("viajeros", 1))
    if not paquete or not destino or int(paquete.get("disponibles", 0)) < viajeros or int(destino.get("disponibles", 0)) < viajeros:
        reserva["estado"] = "pendiente_revision"
        reserva["pago_estado"] = "aprobado"
        reserva["pago_error"] = "Pago aprobado, pero no hay capacidad suficiente para completar la reserva."
    else:
        paquete["disponibles"] = int(paquete.get("disponibles", 0)) - viajeros
        destino["disponibles"] = int(destino.get("disponibles", 0)) - viajeros
        destino["estado"] = "Agotado" if destino["disponibles"] <= 0 else "Disponible"
        paquetes_repository.save(paquetes)
        destino_repository.guardar(destinos)
        reserva["cupos_descontados"] = True
        reserva["estado"] = "confirmada"
        reserva["pago_estado"] = "aprobado"
    reserva["pago_id"] = pago.get("id")
    guardar_reservas(reserva_service)
    return reserva


@reservas_bp.route("/api/pagos/simular", methods=["POST"])
@auth_required()
def simular_pago_reserva():
    from services.reserva_service import reserva_service
    datos = request.get_json(silent=True) or {}
    try:
        reserva_id = int(datos.get("reserva_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "La reserva seleccionada no es válida."}), 400
    reserva = reserva_service.buscar_reserva(reserva_id)
    usuario = request.current_user
    if not reserva:
        return jsonify({"error": "Reserva no encontrada."}), 404
    if usuario.get("rol") != "admin" and reserva.get("id_usuario") != usuario.get("id"):
        return jsonify({"error": "No tienes permisos para pagar esta reserva."}), 403
    if reserva.get("pago_estado") == "aprobado":
        pago_existente = next((item for item in pagos_repository.all() if item.get("reserva_id") == reserva_id), None)
        return jsonify({"status": "aprobado", "mensaje": "Esta reserva ya tiene un pago aprobado.", "pago": pago_existente, "reserva": reserva}), 200
    if reserva.get("estado") not in ("pendiente_pago", "pago_rechazado", "pendiente_pago_presencial"):
        return jsonify({"error": "La reserva no admite una nueva operación de pago."}), 409
    try:
        pago = simular_pago(reserva, datos.get("metodo"), datos.get("datos"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if pago["estado"] == "aprobado":
        confirmar_reserva_pagada(reserva, pago)
    elif pago["estado"] == "rechazado":
        reserva["pago_estado"] = "rechazado"
        reserva["estado"] = "pago_rechazado"
        guardar_reservas(reserva_service)
    else:
        reserva["pago_estado"] = "pendiente"
        reserva["estado"] = "pendiente_pago_presencial"
        guardar_reservas(reserva_service)
    guardar_pago(pago["id"], reserva_id, pago["estado"], pago)
    return jsonify({"status": reserva.get("estado"), "pago": pago, "reserva": reserva}), 201


@reservas_bp.route("/api/pagos/<int:reserva_id>/confirmar-efectivo", methods=["POST"])
@auth_required(admin=True)
def confirmar_pago_efectivo(reserva_id):
    from services.reserva_service import reserva_service
    reserva = reserva_service.buscar_reserva(reserva_id)
    if not reserva:
        return jsonify({"error": "Reserva no encontrada."}), 404
    if reserva.get("pago_estado") == "aprobado":
        return jsonify({"status": "confirmada", "reserva": reserva}), 200
    pago = simular_pago(reserva, "efectivo", {})
    pago["estado"] = "aprobado"
    pago["resultado"] = "aprobado"
    pago["mensaje"] = "Pago en oficina confirmado por administración."
    confirmar_reserva_pagada(reserva, pago)
    guardar_pago(pago["id"], reserva_id, pago["estado"], pago)
    return jsonify({"status": reserva.get("estado"), "pago": pago, "reserva": reserva}), 200


@reservas_bp.route("/api/pagos/<int:reserva_id>", methods=["GET"])
@auth_required()
def estado_pago_reserva(reserva_id):
    from services.reserva_service import reserva_service
    reserva = reserva_service.buscar_reserva(reserva_id)
    usuario = request.current_user
    if not reserva:
        return jsonify({"error": "Reserva no encontrada."}), 404
    if usuario.get("rol") != "admin" and reserva.get("id_usuario") != usuario.get("id"):
        return jsonify({"error": "No tienes permisos para consultar esta reserva."}), 403
    return jsonify({
        "reserva_id": reserva_id,
        "estado": reserva.get("estado"),
        "pago_estado": reserva.get("pago_estado", "pendiente"),
        "importe_total": reserva.get("importe_total", 0),
        "pago_configurado": True,
        "configuracion": configuracion_pago(),
    })
