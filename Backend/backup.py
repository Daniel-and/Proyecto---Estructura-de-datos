"""Crea una copia comprimida de los datos JSON del prototipo."""
from datetime import datetime
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Data"
BACKUPS = ROOT / "Backups"
BACKUPS.mkdir(exist_ok=True)
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
target = BACKUPS / f"qhapaq_backup_{stamp}.zip"
with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
    for file in DATA.glob("*.json"):
        archive.write(file, arcname=f"Data/{file.name}")
print(f"Copia de seguridad creada: {target}")
