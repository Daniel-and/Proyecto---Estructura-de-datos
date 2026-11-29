import os
import platform


def _entero_env(nombre, defecto):
    try:
        return int(os.getenv(nombre, defecto))
    except (TypeError, ValueError):
        return defecto


def host_predeterminado():
    if os.getenv("QHAPAQ_HOST"):
        return os.environ["QHAPAQ_HOST"]

    return "0.0.0.0" if os.getenv("COLAB_RELEASE_TAG") else "127.0.0.1"


class Config:
    DEBUG = os.getenv("QHAPAQ_DEBUG", "0") == "1"
    HOST = host_predeterminado()
    PORT = _entero_env("QHAPAQ_PORT", _entero_env("PORT", 5055))
    JSON_SORT_KEYS = False


def configuracion_servidor():
    return {
        "host": Config.HOST,
        "port": Config.PORT,
        "es_windows": platform.system() == "Windows",
        "es_colab": bool(os.getenv("COLAB_RELEASE_TAG"))
    }