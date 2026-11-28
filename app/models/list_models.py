"""Qt list models for QML. Dict-backed so pages stay simple; ListView only instantiates visible rows."""
from __future__ import annotations

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt


class DictListModel(QAbstractListModel):
    def __init__(self, roles: list[str], parent=None):
        super().__init__(parent)
        self._roles = roles
        self._rows: list[dict] = []
        self._role_ids = {Qt.UserRole + 1 + i: r for i, r in enumerate(roles)}

    def roleNames(self):
        return {k: QByteArray(v.encode()) for k, v in self._role_ids.items()}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self._rows):
            return None
        key = self._role_ids.get(role)
        return self._rows[index.row()].get(key) if key else None

    def set_rows(self, rows: list[dict]):
        self.beginResetModel()
        self._rows = rows
        self.endResetModel()

    def update_row(self, key: str, value, changes: dict):
        for i, r in enumerate(self._rows):
            if r.get(key) == value:
                r.update(changes)
                ix = self.index(i)
                self.dataChanged.emit(ix, ix)
                return True
        return False

    def rows(self) -> list[dict]:
        return self._rows
