"""Qt table model for deal results."""

from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QColor


def _fmt_money(cents: float | int) -> str:
    v = float(cents) / 100.0
    return f"${v:,.2f}"


class ResultsTableModel(QAbstractTableModel):
    HEADERS = [
        "Title",
        "Price",
        "Est. value",
        "Profit",
        "ROI %",
        "Score",
        "Likes",
        "Brand",
        "URL",
    ]

    def __init__(self) -> None:
        super().__init__()
        self._rows: list[dict] = []
        self._highlight_min: float = 60.0

    def set_highlight_threshold(self, value: float) -> None:
        self._highlight_min = float(value)

    def set_rows(self, rows: list[dict]) -> None:
        self.beginResetModel()
        self._rows = list(rows)
        self.endResetModel()

    def all_rows(self) -> list[dict]:
        return list(self._rows)

    def row_for_index(self, index: QModelIndex) -> dict | None:
        if not index.isValid() or index.row() >= len(self._rows):
            return None
        return self._rows[index.row()]

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        if parent.isValid():
            return 0
        return len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        if parent.isValid():
            return 0
        return len(self.HEADERS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole):  # noqa: N802
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal and 0 <= section < len(self.HEADERS):
            return self.HEADERS[section]
        return None

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):  # noqa: N802
        if not index.isValid() or index.row() >= len(self._rows):
            return None
        row = self._rows[index.row()]
        col = index.column()
        if role == Qt.DisplayRole:
            if col == 0:
                t = row.get("title") or ""
                return t[:120] + ("…" if len(t) > 120 else "")
            if col == 1:
                return _fmt_money(row.get("price_cents", 0))
            if col == 2:
                return _fmt_money(row.get("estimated_cents", 0))
            if col == 3:
                return _fmt_money(row.get("profit_cents", 0))
            if col == 4:
                return f"{row.get('roi_percent', 0):.1f}%"
            if col == 5:
                return f"{row.get('score', 0):.1f}"
            if col == 6:
                return str(row.get("likes", 0))
            if col == 7:
                return str(row.get("brand", ""))
            if col == 8:
                return row.get("url", "")
        if role == Qt.BackgroundRole:
            score = float(row.get("score", 0))
            if score >= self._highlight_min:
                return QColor(255, 243, 205)
        if role == Qt.UserRole:
            return row.get("score", 0)
        return None
