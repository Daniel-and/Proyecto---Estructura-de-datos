from repositories.destino_repository import destino_repository
destinos = {
    "DST-001": {"nombre": "Machu Picchu", "ubicacion": "Cusco, Perú", "categoria": "Arqueológico", "precio": 1250, "disponibles": 8, "estado": "Disponible", "imagen": "https://images.unsplash.com/photo-1526392060635-9d6019884377?auto=format&fit=crop&w=1000&q=85", "descripcion": "Explora la ciudadela inca entre montañas y nubes."},
    "DST-002": {"nombre": "Reserva Nacional Pacaya Samiria", "ubicacion": "Loreto, Perú", "categoria": "Naturaleza", "precio": 890, "disponibles": 6, "estado": "Disponible", "imagen": "https://images.unsplash.com/photo-1516026672322-bc52d61a55d5?auto=format&fit=crop&w=1000&q=85", "descripcion": "Navega por ríos amazónicos y descubre su biodiversidad."},
    "DST-003": {"nombre": "Cañón del Colca", "ubicacion": "Arequipa, Perú", "categoria": "Aventura", "precio": 650, "disponibles": 5, "estado": "Disponible", "imagen": "https://images.unsplash.com/photo-1589802829985-817e51171b92?auto=format&fit=crop&w=1000&q=85", "descripcion": "Miradores, pueblos tradicionales y paisajes impresionantes."},
    "DST-004": {"nombre": "Montaña de 7 Colores", "ubicacion": "Cusco, Perú", "categoria": "Aventura", "precio": 420, "disponibles": 10, "estado": "Disponible", "imagen": "https://images.unsplash.com/photo-1464822759023-fed622ff2c3b?auto=format&fit=crop&w=1000&q=85", "descripcion": "Una caminata de altura hacia uno de los paisajes más singulares del país."},
    "DST-005": {"nombre": "Lago Titicaca", "ubicacion": "Puno, Perú", "categoria": "Naturaleza", "precio": 560, "disponibles": 7, "estado": "Disponible", "imagen": "https://images.unsplash.com/photo-1519681393784-d120267933ba?auto=format&fit=crop&w=1000&q=85", "descripcion": "Conoce las islas del lago navegable más alto del mundo."},
    "DST-006": {"nombre": "Centro Histórico de Lima", "ubicacion": "Lima, Perú", "categoria": "Cultural", "precio": 180, "disponibles": 15, "estado": "Disponible", "imagen": "https://images.unsplash.com/photo-1531968455001-5c5272a41129?auto=format&fit=crop&w=1000&q=85", "descripcion": "Arquitectura, plazas y sabores de la capital peruana."},
    "DST-007": {"nombre": "Líneas de Nazca", "ubicacion": "Ica, Perú", "categoria": "Arqueológico", "precio": 740, "disponibles": 4, "estado": "Disponible", "imagen": "https://images.unsplash.com/photo-1530789253388-582c481c54b0?auto=format&fit=crop&w=1000&q=85", "descripcion": "Descubre los geoglifos que siguen despertando preguntas."},
    "DST-008": {"nombre": "Paracas y Huacachina", "ubicacion": "Ica, Perú", "categoria": "Aventura", "precio": 390, "disponibles": 12, "estado": "Disponible", "imagen": "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=1000&q=85", "descripcion": "Desierto, oasis y costa en una escapada inolvidable."},
    "DST-009": {"nombre": "Kuélap", "ubicacion": "Amazonas, Perú", "categoria": "Arqueológico", "precio": 680, "disponibles": 0, "estado": "Agotado", "imagen": "https://images.unsplash.com/photo-1469474968028-56623f02e42e?auto=format&fit=crop&w=1000&q=85", "descripcion": "Visita la monumental fortaleza preincaica de los Chachapoya."}
}


def obtener_destinos():
    return destinos


def listar_destinos():
    return [
        {"id": identificador, **destino}
        for identificador, destino in destinos.items()
    ]


def obtener_estadisticas_destinos():
    return {
        "total_destinos": len(destinos),
        "disponibles": sum(
            1 for destino in destinos.values()
            if destino["disponibles"] > 0
        )
    }

destinos = destino_repository.cargar(destinos)