import heapq
from itertools import count


class ColaPrioridad:
    """Min-heap estable: menor número = mayor prioridad; FIFO en empates."""
    def __init__(self):
        self._elementos = []
        self._contador = count()

    def esta_vacia(self):
        return not self._elementos

    def agregar(self, elemento, prioridad=3):
        orden = next(self._contador)
        heapq.heappush(self._elementos, (int(prioridad), orden, elemento))

    def siguiente(self):
        return heapq.heappop(self._elementos)[2] if self._elementos else None

    def ver_siguiente(self):
        return self._elementos[0][2] if self._elementos else None

    def obtener_todos(self):
        return [elemento for _, _, elemento in sorted(self._elementos)]

    def __len__(self):
        return len(self._elementos)
