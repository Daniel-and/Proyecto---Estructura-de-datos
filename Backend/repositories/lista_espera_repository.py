
import json
from pathlib import Path


RUTA_DATOS = (
    Path(__file__).resolve().parents[2]
    / "Data"
    / "lista_espera.json"
)


class ListaEsperaRepository:
    def __init__(self):
        RUTA_DATOS.parent.mkdir(parents=True, exist_ok=True)

        if not RUTA_DATOS.exists():
            self.guardar([])

    def obtener_todas(self):
        try:
            datos = json.loads(
                RUTA_DATOS.read_text(encoding="utf-8")
            )

            if not isinstance(datos, list):
                raise ValueError("La lista de espera debe ser una lista JSON.")

            return datos

        except (json.JSONDecodeError, OSError) as error:
            raise RuntimeError(
                f"No se pudo cargar la lista de espera: {error}"
            ) from error

    def guardar(self, solicitudes):
        RUTA_DATOS.write_text(
            json.dumps(solicitudes, ensure_ascii=False, indent=4),
            encoding="utf-8"
        )


lista_espera_repository = ListaEsperaRepository()
