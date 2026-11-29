
from data_structures.linked_list import ListaEnlazadaReservas
from data_structures.priority_queue import ColaPrioridad


# Prueba de la lista enlazada
reservas = ListaEnlazadaReservas()

reservas.agregar({"id": 1, "destino": "Cusco"})
reservas.agregar({"id": 2, "destino": "Iquitos"})

print("Reservas:", reservas.obtener_todas())
print("Buscar ID 2:", reservas.buscar_por_id(2))
print("Cantidad:", len(reservas))

reservas.eliminar_por_id(1)
print("Después de eliminar:", reservas.obtener_todas())


# Prueba de la cola de prioridad
espera = ColaPrioridad()

espera.agregar({"cliente": "Ana"}, prioridad=2)
espera.agregar({"cliente": "Luis"}, prioridad=1)
espera.agregar({"cliente": "Pedro"}, prioridad=1)

print("Siguiente en espera:", espera.siguiente())
print("Siguiente en espera:", espera.siguiente())
print("Siguiente en espera:", espera.siguiente())
