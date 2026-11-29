
destinos = {
    "DST-001": {
        "nombre": "Machu Picchu Explorer",
        "ubicacion": "Cusco, Perú",
        "categoria": "Arqueológico",
        "precio": 1250,
        "disponibles": 10,
        "estado": "Disponible",
        "imagen": (
            "https://images.unsplash.com/"
            "photo-1526392060635-9d6019884377"
            "?auto=format&fit=crop&w=100&q=80"
        ),
    },
    "DST-002": {
        "nombre": "Amazonas Profundo",
        "ubicacion": "Iquitos, Perú",
        "categoria": "Naturaleza",
        "precio": 890,
        "disponibles": 5,
        "estado": "Disponible",
        "imagen": (
            "https://images.unsplash.com/"
            "photo-1516026672322-bc52d61a55d5"
            "?auto=format&fit=crop&w=100&q=80"
        ),
    },
    "DST-003": {
        "nombre": "Colca Canyon Trek",
        "ubicacion": "Arequipa, Perú",
        "categoria": "Aventura",
        "precio": 650,
        "disponibles": 0,
        "estado": "Agotado",
        "imagen": (
            "https://images.unsplash.com/"
            "photo-1589802829985-817e51171b92"
            "?auto=format&fit=crop&w=100&q=80"
        ),
    },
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
