import json
from pathlib import Path
from threading import RLock

DATA_DIR = Path(__file__).resolve().parents[2] / 'Data'
_LOCK = RLock()

class JSONRepository:
    def __init__(self, filename, default=None):
        self.path = DATA_DIR / filename
        self.default = [] if default is None else default
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.save(self.default)

    def all(self):
        with _LOCK:
            try:
                value = json.loads(self.path.read_text(encoding='utf-8'))
                return value
            except (json.JSONDecodeError, OSError) as exc:
                raise RuntimeError(f'No se pudo leer {self.path.name}: {exc}') from exc

    def save(self, value):
        with _LOCK:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + '.tmp')
            tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
            tmp.replace(self.path)

    def next_id(self, prefix):
        rows = self.all()
        nums = []
        for row in rows:
            match = __import__('re').search(r'(\d+)$', str(row.get('id', '')))
            if match: nums.append(int(match.group(1)))
        return f'{prefix}-{max(nums, default=0)+1:03d}'
