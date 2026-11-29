
from services.reserva_service import ReservaService


servicio = ReservaService()

reserva = servicio.crear_reserva(
    cliente="Daniel",
    destino="Cusco",
    viajeros=2
)

print("Reserva creada:", reserva)
print("Todas las reservas:", servicio.listar_reservas())
print("Buscar reserva:", servicio.buscar_reserva(1))

servicio.agregar_lista_espera(
    cliente="Ana",
    destino="Iquitos",
    prioridad=2
)

servicio.agregar_lista_espera(
    cliente="Luis",
    destino="Cusco",
    prioridad=1
)

print("Primera solicitud atendida:", servicio.atender_lista_espera())
print("Estadísticas:", servicio.obtener_estadisticas())
