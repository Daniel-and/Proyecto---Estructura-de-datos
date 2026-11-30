
from data_structures.linked_list import ListaEnlazadaReservas
from data_structures.priority_queue import ColaPrioridad
from repositories.reserva_repository import reserva_repository
from repositories.lista_espera_repository import lista_espera_repository


class ReservaService:
    def __init__(self):
        self.reservas = ListaEnlazadaReservas()
        self.lista_espera = ColaPrioridad()
        self.siguiente_id = 1

        # Recuperar la lista de espera guardada.
        for solicitud in lista_espera_repository.obtener_todas():
            self.lista_espera.agregar(
                solicitud,
                solicitud.get("prioridad", 0)
            )

        # Recuperar las reservas guardadas.
        for reserva in reserva_repository.obtener_todas():
            self.reservas.agregar(reserva)
            self.siguiente_id = max(
                self.siguiente_id,
                reserva.get("id", 0) + 1
            )

    def crear_reserva(self, cliente, destino, viajeros=1, correo=None, telefono=None, fecha_viaje=None, estado="confirmada"):
        if not isinstance(cliente, str) or not cliente.strip():
            raise ValueError("El cliente es obligatorio.")

        if not isinstance(destino, str) or not destino.strip():
            raise ValueError("El destino es obligatorio.")

        if (
            not isinstance(viajeros, int)
            or isinstance(viajeros, bool)
            or viajeros < 1
        ):
            raise ValueError("Los viajeros deben ser un entero positivo.")

        reserva = {
            "id": self.siguiente_id,
            "cliente": cliente.strip(),
            "destino": destino.strip(),
            "viajeros": viajeros,
            "correo": correo,
            "telefono": telefono,
            "fecha_viaje": fecha_viaje,
            "estado": estado
        }

        self.reservas.agregar(reserva)

        reserva_repository.guardar_todas(
            self.reservas.obtener_todas()
        )

        self.siguiente_id += 1
        return reserva

    def listar_reservas(self):
        return self.reservas.obtener_todas()

    def buscar_reserva(self, reserva_id):
        return self.reservas.buscar_por_id(reserva_id)

    def actualizar_reserva(self, reserva_actualizada):
        reserva = self.buscar_reserva(reserva_actualizada.get("id"))
        if not reserva:
            return False
        reserva.update(reserva_actualizada)
        reserva_repository.guardar_todas(self.reservas.obtener_todas())
        return reserva

    def cancelar_reserva(self, reserva_id):
        eliminada = self.reservas.eliminar_por_id(reserva_id)

        if eliminada:
            reserva_repository.guardar_todas(
                self.reservas.obtener_todas()
            )

        return eliminada

    def agregar_lista_espera(self, cliente, destino, prioridad=0, correo=None, telefono=None, fecha_viaje=None, viajeros=1):
        if not isinstance(cliente, str) or not cliente.strip():
            raise ValueError("El cliente es obligatorio.")

        if not isinstance(destino, str) or not destino.strip():
            raise ValueError("El destino es obligatorio.")

        if (
            not isinstance(prioridad, int)
            or isinstance(prioridad, bool)
        ):
            raise ValueError("La prioridad debe ser un entero.")

        solicitud = {
            "cliente": cliente.strip(),
            "destino": destino.strip(),
            "prioridad": prioridad,
            "tipo_cliente": {1: "vip", 2: "frecuente", 3: "regular"}.get(prioridad, "regular"),
            "fecha_solicitud": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
            "correo": correo,
            "telefono": telefono,
            "fecha_viaje": fecha_viaje,
            "viajeros": viajeros
        }

        self.lista_espera.agregar(solicitud, prioridad)

        # Guardar la lista de espera actualizada.
        lista_espera_repository.guardar(
            self.lista_espera.obtener_todos()
        )

        return solicitud

    def atender_lista_espera(self):
        solicitud = self.lista_espera.siguiente()

        # Guardar la lista después de atender una solicitud.
        if solicitud is not None:
            lista_espera_repository.guardar(
                self.lista_espera.obtener_todos()
            )

        return solicitud

    def actualizar_solicitud_lista(self, indice, estado):
        solicitudes = self.lista_espera.obtener_todos()
        if indice < 0 or indice >= len(solicitudes):
            return None
        solicitudes[indice]['estado'] = estado
        nueva_cola = ColaPrioridad()
        for solicitud in solicitudes:
            nueva_cola.agregar(solicitud, solicitud.get('prioridad', 3))
        self.lista_espera = nueva_cola
        lista_espera_repository.guardar(solicitudes)
        return solicitudes[indice]

    def obtener_estadisticas(self):
        return {
            "total_reservas": len(self.reservas),
            "solicitudes_en_espera": len(self.lista_espera)
        }


reserva_service = ReservaService()
