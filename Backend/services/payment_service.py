"""Pagos simulados para la demostración académica de Qhapaq Travel."""

from datetime import datetime, timezone
import hashlib
import secrets


METODOS_SIMULADOS = {
    "tarjeta": "Tarjeta",
    "yape": "Yape",
    "plin": "Plin",
    "efectivo": "Efectivo en oficina",
}


def configuracion_pago():
    return {"modo": "simulado_academico", "externo": False, "metodos": list(METODOS_SIMULADOS)}


def pago_configurado():
    return True


def _texto(value):
    return str(value or "").strip()


def _vencimiento_valido(value):
    texto = _texto(value)
    if len(texto) != 5 or texto[2] != "/":
        return False
    try:
        mes, anio = int(texto[:2]), int(texto[3:])
    except ValueError:
        return False
    return 1 <= mes <= 12 and 0 <= anio <= 99


def _codigo_operacion(reserva_id):
    semilla = f"{reserva_id}-{datetime.now(timezone.utc).isoformat()}-{secrets.token_hex(4)}"
    digest = hashlib.sha256(semilla.encode("utf-8")).hexdigest()[:10].upper()
    return f"SIM-{digest}"


def simular_pago(reserva, metodo, datos):
    """Valida datos ficticios y devuelve el resultado sin guardar datos sensibles."""
    metodo = _texto(metodo).lower()
    datos = datos if isinstance(datos, dict) else {}
    if metodo not in METODOS_SIMULADOS:
        raise ValueError("Método de pago simulado no válido.")

    resultado = {
        "id": _codigo_operacion(reserva.get("id")),
        "reserva_id": reserva.get("id"),
        "metodo": metodo,
        "metodo_nombre": METODOS_SIMULADOS[metodo],
        "importe": reserva.get("importe_total", 0),
        "moneda": "PEN",
        "creado_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }

    if metodo == "efectivo":
        resultado.update({
            "estado": "pendiente_pago_presencial",
            "resultado": "pendiente",
            "mensaje": "La reserva quedó pendiente hasta que un administrador registre el pago en oficina.",
        })
        return resultado

    if metodo == "tarjeta":
        numero = "".join(character for character in _texto(datos.get("numero")) if character.isdigit())
        vencimiento = _texto(datos.get("vencimiento"))
        cvv = "".join(character for character in _texto(datos.get("cvv")) if character.isdigit())
        titular = _texto(datos.get("titular"))
        if titular == "" or not _vencimiento_valido(vencimiento) or len(cvv) != 3 or len(numero) != 16:
            raise ValueError("Completa los datos de la tarjeta con un formato válido.")
        aprobado = True
        resultado["ultimos_cuatro"] = numero[-4:]
    else:
        celular = "".join(character for character in _texto(datos.get("celular")) if character.isdigit())
        pin = "".join(character for character in _texto(datos.get("pin")) if character.isdigit())
        if len(celular) != 9 or len(pin) != 6:
            raise ValueError("Ingresa un celular de 9 dígitos y un PIN de 6 dígitos.")
        aprobado = True

    resultado.update({
        "estado": "aprobado" if aprobado else "rechazado",
        "resultado": "aprobado" if aprobado else "rechazado",
        "mensaje": "Pago aprobado." if aprobado else "Pago rechazado.",
    })
    return resultado
