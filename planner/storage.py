import json
import os
import threading
from pathlib import Path

from django.conf import settings

_lock = threading.Lock()


class JsonTable:
    """
    One JSON file per entity (users.json, teams.json ...).
    Data is stored as {"<id>": {record}} so lookup by id is O(1).
    """

    def __init__(self, name):
        self.name = name

    @property
    def path(self):
        return Path(settings.DB_DIR) / f"{self.name}.json"

    def _read(self):
        if not self.path.exists():
            return {}
        with open(self.path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _write(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # write to a temp file first so a crash never leaves a half written file
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, self.path)

    def all(self):
        with _lock:
            return list(self._read().values())

    def get(self, record_id):
        with _lock:
            return self._read().get(record_id)

    def save(self, record):
        with _lock:
            data = self._read()
            data[record["id"]] = record
            self._write(data)
        return record

    def find(self, **filters):
        return [r for r in self.all() if all(r.get(k) == v for k, v in filters.items())]


users_table = JsonTable("users")
teams_table = JsonTable("teams")
boards_table = JsonTable("boards")
tasks_table = JsonTable("tasks")
