"""Main application window."""

from __future__ import annotations

import webbrowser
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QMenuBar,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from depop_reseller.config.logging_config import setup_logging
from depop_reseller.config.settings import default_brand_multipliers_path, load_settings
from depop_reseller.gui.models import ResultsTableModel
from depop_reseller.gui.workers import ScanWorker, start_scan_thread
from depop_reseller.notify.discord import test_discord_webhook
from depop_reseller.orchestration.service import ScanService
from depop_reseller.processing.export_csv import write_deals_csv_path


class MainWindow(QMainWindow):
    ORG = "DepopReseller"
    APP = "DepopReseller"

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Depop Reseller")
        self.resize(1180, 720)

        self._settings = load_settings()
        setup_logging(self._settings.paths.log_dir, self._settings.log_level)
        self._service = ScanService(self._settings)
        self._thread: tuple | None = None

        self._build_menu()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        body = QHBoxLayout()
        root.addLayout(body)

        self._splitter = QSplitter(Qt.Horizontal)
        body.addWidget(self._splitter)

        left = QWidget()
        left_l = QVBoxLayout(left)
        search_box = QGroupBox("Search")
        sf = QFormLayout(search_box)
        self._keywords = QPlainTextEdit()
        self._keywords.setPlaceholderText("One keyword per line (e.g. carhartt jacket)")
        self._keywords.setFixedHeight(100)
        sf.addRow("Keywords", self._keywords)

        self._expand_typos = QCheckBox("Include typo / variant searches")
        self._expand_typos.setChecked(False)
        sf.addRow(self._expand_typos)

        self._headless = QCheckBox("Headless browser")
        self._headless.setChecked(self._settings.scraper.headless)
        sf.addRow(self._headless)

        self._max_pages = QSpinBox()
        self._max_pages.setRange(1, 50)
        self._max_pages.setValue(self._settings.scraper.max_pages_per_keyword)
        sf.addRow("Max scroll rounds", self._max_pages)

        self._concurrent = QSpinBox()
        self._concurrent.setRange(1, 4)
        self._concurrent.setValue(self._settings.scraper.max_concurrent_keywords)
        sf.addRow("Concurrent keywords", self._concurrent)

        self._alert_score = QSpinBox()
        self._alert_score.setRange(0, 100)
        self._alert_score.setValue(int(self._settings.deal.alert_min_score))
        sf.addRow("Alert min score", self._alert_score)

        self._highlight_score = QSpinBox()
        self._highlight_score.setRange(0, 100)
        self._highlight_score.setValue(int(self._settings.deal.highlight_min_score))
        sf.addRow("Highlight min score", self._highlight_score)

        alert_hint = QLabel(
            "Discord and desktop notifications run only when a deal’s Score is ≥ Alert min score "
            "(not on every scan). Use “Test webhook” below to verify Discord."
        )
        alert_hint.setWordWrap(True)
        sf.addRow(alert_hint)

        brand_row = QHBoxLayout()
        self._brand_path = QLineEdit()
        self._set_default_brand_path_if_needed()
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse_brand_file)
        brand_row.addWidget(self._brand_path)
        brand_row.addWidget(browse)
        sf.addRow("Brand multipliers", brand_row)

        wh_row = QHBoxLayout()
        self._webhook = QLineEdit()
        self._webhook.setPlaceholderText("https://discord.com/api/webhooks/…")
        if self._settings.discord_webhook_url:
            self._webhook.setText(self._settings.discord_webhook_url)
        test_wh = QPushButton("Test webhook")
        test_wh.clicked.connect(self._test_discord_webhook)
        wh_row.addWidget(self._webhook)
        wh_row.addWidget(test_wh)
        sf.addRow("Discord webhook", wh_row)

        btn_row = QHBoxLayout()
        self._start = QPushButton("Start scan")
        self._stop = QPushButton("Stop")
        self._stop.setEnabled(False)
        self._start.clicked.connect(self._on_start)
        self._stop.clicked.connect(self._on_stop)
        btn_row.addWidget(self._start)
        btn_row.addWidget(self._stop)
        sf.addRow(btn_row)

        reload_btn = QPushButton("Reload brand JSON")
        reload_btn.clicked.connect(self._reload_brands_ui)
        sf.addRow(reload_btn)

        left_l.addWidget(search_box)

        last_box = QGroupBox("Last run (per keyword)")
        last_l = QVBoxLayout(last_box)
        self._last_run = QPlainTextEdit()
        self._last_run.setReadOnly(True)
        self._last_run.setPlaceholderText("Progress and errors appear here during a scan.")
        self._last_run.setMaximumHeight(100)
        self._last_run.setStyleSheet("font-family: monospace; font-size: 11px;")
        last_l.addWidget(self._last_run)
        left_l.addWidget(last_box)

        left_l.addStretch()

        right_wrap = QWidget()
        right_l = QVBoxLayout(right_wrap)
        self._table = QTableView()
        self._model = ResultsTableModel()
        self._table.setModel(self._model)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.doubleClicked.connect(self._open_selected_url)
        self._table.horizontalHeader().setStretchLastSection(True)
        right_l.addWidget(self._table)

        self._splitter.addWidget(left)
        self._splitter.addWidget(right_wrap)
        self._splitter.setStretchFactor(1, 1)

        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.showMessage("Ready")

        act = QAction("Open selected URL", self)
        act.triggered.connect(self._open_selected_url)
        act.setShortcut("Ctrl+O")
        self.addAction(act)

        self._load_ui_settings()

    def _build_menu(self) -> None:
        bar = QMenuBar(self)
        self.setMenuBar(bar)
        file_menu = bar.addMenu("&File")
        self._export_act = QAction("Export results as CSV…", self)
        self._export_act.setEnabled(False)
        self._export_act.triggered.connect(self._export_csv)
        file_menu.addAction(self._export_act)
        file_menu.addSeparator()
        quit_act = QAction("E&xit", self)
        quit_act.setShortcut("Ctrl+Q")
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

    def _set_default_brand_path_if_needed(self) -> None:
        default_p = default_brand_multipliers_path()
        cur = Path(self._settings.paths.brand_multipliers_path)
        if cur.is_file():
            self._brand_path.setText(str(cur.resolve()))
        elif default_p.is_file():
            self._brand_path.setText(str(default_p.resolve()))
        else:
            self._brand_path.setText(str(default_p))

    def _qsettings(self) -> QSettings:
        return QSettings(self.ORG, self.APP)

    def _load_ui_settings(self) -> None:
        s = self._qsettings()
        g = s.value("geometry")
        if g is not None:
            self.restoreGeometry(g)
        sp = s.value("splitter")
        if sp is not None:
            self._splitter.restoreState(sp)
        kw = s.value("keywords", "")
        if isinstance(kw, str) and kw.strip():
            self._keywords.setPlainText(kw)
        self._expand_typos.setChecked(s.value("expand_typos", False, bool))
        self._headless.setChecked(s.value("headless", self._settings.scraper.headless, bool))
        self._max_pages.setValue(int(s.value("max_pages", self._max_pages.value())))
        self._concurrent.setValue(int(s.value("concurrent", self._concurrent.value())))
        self._alert_score.setValue(int(s.value("alert_score", self._alert_score.value())))
        self._highlight_score.setValue(int(s.value("highlight_score", self._highlight_score.value())))
        bp = s.value("brand_path", "")
        if isinstance(bp, str) and bp.strip() and Path(bp).is_file():
            self._brand_path.setText(bp)
        else:
            self._set_default_brand_path_if_needed()

    def _save_ui_settings(self) -> None:
        s = self._qsettings()
        s.setValue("geometry", self.saveGeometry())
        s.setValue("splitter", self._splitter.saveState())
        s.setValue("keywords", self._keywords.toPlainText())
        s.setValue("expand_typos", self._expand_typos.isChecked())
        s.setValue("headless", self._headless.isChecked())
        s.setValue("max_pages", self._max_pages.value())
        s.setValue("concurrent", self._concurrent.value())
        s.setValue("alert_score", self._alert_score.value())
        s.setValue("highlight_score", self._highlight_score.value())
        s.setValue("brand_path", self._brand_path.text().strip())
        # Webhook intentionally not persisted (secret); use env DEPOP_RESELLER_DISCORD_WEBHOOK or config.toml

    def closeEvent(self, event: QCloseEvent) -> None:
        self._save_ui_settings()
        super().closeEvent(event)

    def _browse_brand_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Brand multipliers JSON", "", "JSON (*.json)")
        if path:
            self._brand_path.setText(path)

    def _reload_brands_ui(self) -> None:
        self._status.showMessage("Brand file path updated — next scan will use it.")

    def _test_discord_webhook(self) -> None:
        url = self._webhook.text().strip()
        if not url:
            QMessageBox.warning(self, "Discord", "Paste your full webhook URL first.")
            return
        ok, err = test_discord_webhook(url)
        if ok:
            QMessageBox.information(
                self,
                "Discord",
                "Test message sent. Check the channel (and delete the test if you like).",
            )
        else:
            QMessageBox.warning(self, "Discord webhook failed", err)

    def _export_csv(self) -> None:
        rows = self._model.all_rows()
        if not rows:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export results as CSV",
            "",
            "CSV (*.csv);;All files (*.*)",
        )
        if not path:
            return
        p = Path(path)
        if p.suffix.lower() != ".csv":
            p = p.with_suffix(".csv")
        try:
            write_deals_csv_path(rows, p)
        except OSError as e:
            QMessageBox.critical(self, "Export failed", str(e))
            return
        self._status.showMessage(f"Exported {len(rows)} rows to {p}")

    def _apply_ui_to_settings(self) -> None:
        self._settings.scraper.headless = self._headless.isChecked()
        self._settings.scraper.max_pages_per_keyword = self._max_pages.value()
        self._settings.scraper.max_concurrent_keywords = self._concurrent.value()
        self._settings.deal.alert_min_score = float(self._alert_score.value())
        self._settings.deal.highlight_min_score = float(self._highlight_score.value())
        self._settings.discord_webhook_url = self._webhook.text().strip()
        bp = Path(self._brand_path.text().strip())
        if bp.is_file():
            self._settings.paths.brand_multipliers_path = bp
        self._service.reload_settings(self._settings)

    def _parse_keywords(self) -> list[str]:
        text = self._keywords.toPlainText()
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        return lines

    def _on_start(self) -> None:
        kws = self._parse_keywords()
        if not kws:
            QMessageBox.warning(self, "Keywords", "Enter at least one keyword.")
            return
        self._last_run.clear()
        self._apply_ui_to_settings()
        self._save_ui_settings()
        self._start.setEnabled(False)
        self._stop.setEnabled(True)
        self._status.showMessage("Scanning…")

        brand = Path(self._brand_path.text().strip()) if self._brand_path.text().strip() else None

        thread, worker = start_scan_thread(
            self._service,
            kws,
            self._expand_typos.isChecked(),
            brand if brand and brand.is_file() else default_brand_multipliers_path(),
        )
        worker.keyword_done.connect(self._on_keyword_done)
        worker.deals_updated.connect(self._on_deals)
        worker.failed.connect(self._on_failed)
        worker.finished.connect(self._scan_finished)
        self._thread = (thread, worker)
        thread.start()

    def _on_stop(self) -> None:
        self._service.cancel()
        self._status.showMessage("Stop requested…")

    def _on_keyword_done(self, kw: str, rows: int, err: object) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {kw}: {rows} rows"
        if err:
            line += f" — ERROR: {err}"
        self._last_run.appendPlainText(line)
        msg = f"{kw}: {rows} rows"
        if err:
            msg += f" — error: {err}"
        self._status.showMessage(msg)

    def _on_deals(self, deals: list[dict]) -> None:
        self._model.set_highlight_threshold(float(self._highlight_score.value()))
        self._model.set_rows(deals)
        self._export_act.setEnabled(bool(deals))

    def _on_failed(self, msg: str) -> None:
        self._last_run.appendPlainText(f"FAILED: {msg}")
        QMessageBox.critical(self, "Scan error", msg)

    def _scan_finished(self) -> None:
        self._start.setEnabled(True)
        self._stop.setEnabled(False)
        self._status.showMessage("Idle")
        self._thread = None

    def _open_selected_url(self) -> None:
        idx = self._table.currentIndex()
        row = self._model.row_for_index(idx)
        if not row:
            return
        url = row.get("url")
        if url:
            webbrowser.open(url)
