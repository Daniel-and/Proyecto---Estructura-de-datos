class NodoReserva:
    def __init__(self, reserva):
        self.reserva = reserva
        self.siguiente = None


class ListaEnlazadaReservas:
    def __init__(self):
        self.cabeza = None
        self.cola = None
        self.tamano = 0

    def esta_vacia(self):
        return self.cabeza is None

    def agregar(self, reserva):
        nuevo = NodoReserva(reserva)

        if self.esta_vacia():
            self.cabeza = self.cola = nuevo
        else:
            self.cola.siguiente = nuevo
            self.cola = nuevo
        self.tamano += 1

    def obtener_todas(self):
        reservas = []
        actual = self.cabeza

        while actual is not None:
            reservas.append(actual.reserva)
            actual = actual.siguiente

        return reservas

    def buscar_por_id(self, reserva_id):
        actual = self.cabeza

        while actual is not None:
            if actual.reserva.get("id") == reserva_id:
                return actual.reserva

            actual = actual.siguiente

        return None

    def eliminar_por_id(self, reserva_id):
        actual = self.cabeza
        anterior = None

        while actual is not None:
            if actual.reserva.get("id") == reserva_id:
                if anterior is None:
                    self.cabeza = actual.siguiente
                else:
                    anterior.siguiente = actual.siguiente

                if actual is self.cola:
                    self.cola = anterior
                if self.cabeza is None:
                    self.cola = None
                self.tamano -= 1
                return True

            anterior = actual
            actual = actual.siguiente

        return False

    def __len__(self):
        return self.tamano
