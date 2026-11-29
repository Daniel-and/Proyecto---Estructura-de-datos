
import heapq
from itertools import count


class ColaPrioridad:
    def __init__(self):
        self._elementos = []
        self._contador = count()

    def esta_vacia(self):
        return len(self._elementos) == 0

    def agregar(self, elemento, prioridad=0):
        orden = next(self._contador)

        heapq.heappush(
            self._elementos,
            (prioridad, orden, elemento)
        )

    def siguiente(self):
        if self.esta_vacia():
            return None

        return heapq.heappop(self._elementos)[2]

    def ver_siguiente(self):
        if self.esta_vacia():
            return None

        return self._elementos[0][2]

    def obtener_todos(self):
        return [
            elemento
            for prioridad, orden, elemento
            in sorted(self._elementos)
        ]

    def __len__(self):
        return len(self._elementos)
