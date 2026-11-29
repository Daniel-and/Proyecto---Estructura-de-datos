
import json
from pathlib import Path


RUTA_DATOS = (
    Path(__file__).resolve().parents[2]
    / "Data"
    / "reservas.json"
)


class ReservaRepository:
    def __init__(self):
        self._preparar_archivo()

    def _preparar_archivo(self):
        RUTA_DATOS.parent.mkdir(parents=True, exist_ok=True)

        if not RUTA_DATOS.exists():
            RUTA_DATOS.write_text("[]", encoding="utf-8")

    def obtener_todas(self):
        try:
            contenido = RUTA_DATOS.read_text(encoding="utf-8")
            datos = json.loads(contenido)
            return datos if isinstance(datos, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def guardar_todas(self, reservas):
        RUTA_DATOS.write_text(
            json.dumps(reservas, ensure_ascii=False, indent=4),
            encoding="utf-8"
        )


reserva_repository = ReservaRepository()
