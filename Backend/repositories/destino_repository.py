
import json
from pathlib import Path


RUTA_DATOS = (
    Path(__file__).resolve().parents[2]
    / "Data"
    / "destinos.json"
)


class DestinoRepository:
    def cargar(self, valores_iniciales):
        RUTA_DATOS.parent.mkdir(parents=True, exist_ok=True)

        if not RUTA_DATOS.exists():
            self.guardar(valores_iniciales)
            return valores_iniciales

        try:
            datos = json.loads(
                RUTA_DATOS.read_text(encoding="utf-8")
            )

            if not isinstance(datos, dict):
                raise ValueError("El archivo de destinos debe ser un objeto JSON.")

            # Incorporar destinos nuevos sin borrar los datos guardados.
            for identificador, destino in valores_iniciales.items():
                if identificador not in datos:
                    datos[identificador] = destino

            self.guardar(datos)
            return datos

        except (json.JSONDecodeError, OSError) as error:
            raise RuntimeError(
                f"No se pudieron cargar los destinos: {error}"
            ) from error

    def guardar(self, destinos):
        RUTA_DATOS.write_text(
            json.dumps(destinos, ensure_ascii=False, indent=4),
            encoding="utf-8"
        )


destino_repository = DestinoRepository()
