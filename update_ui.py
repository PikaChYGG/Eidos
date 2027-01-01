"""Eidos update controls for the desktop window."""
import os
from PySide6.QtCore import QObject, QThread, Signal, QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QMenu, QMessageBox,
                               QProgressBar, QPushButton, QVBoxLayout)
from app_version import VERSION
from updater import check_release, download_release, RELEASES_PAGE, UpdateCancelled


class UpdateWorker(QThread):
    result = Signal(object)
    failure = Signal(str)
    progress = Signal(int)

    def __init__(self, release=None, parent=None):
        super().__init__(parent)
        self.release = release

    def run(self):
        try:
            if self.release:
                result = download_release(self.release, self.progress.emit, self.isInterruptionRequested)
            else:
                result = check_release()
            self.result.emit(result)
        except UpdateCancelled:
            self.failure.emit("Загрузка отменена.")
        except Exception as exc:
            self.failure.emit(str(exc))


class UpdateControls(QObject):
    install_requested = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.window = parent
        self.release = None
        self.worker = None
        self.message = "Проверка ещё не выполнялась"
        self.downloading = False
        self.button = QPushButton("Обновления  ·  v" + VERSION, parent)
        self.button.setObjectName("updateButton")
        self.menu = QMenu(self.button)
        self.menu.setStyleSheet("""
            QMenu { background: #191126; color: #f2e7ff; border: 1px solid #67418a;
                    border-radius: 12px; padding: 8px; }
            QMenu::item { padding: 9px 18px; border-radius: 7px; }
            QMenu::item:selected { background: #432654; }
            QMenu::item:disabled { color: #aa96bf; }
        """)
        self.menu.aboutToShow.connect(self.populate_menu)
        self.button.setMenu(self.menu)
        self.banner = QFrame(parent)
        self.banner.setObjectName("updateBanner")
        row = QHBoxLayout(self.banner)
        row.setContentsMargins(15, 11, 15, 11)
        row.setSpacing(12)
        labels = QVBoxLayout()
        labels.setSpacing(3)
        self.head = QLabel()
        self.head.setObjectName("updateHead")
        self.detail = QLabel()
        self.detail.setObjectName("updateDetail")
        self.detail.setTextFormat(Qt.TextFormat.PlainText)
        self.detail.setWordWrap(True)
        labels.addWidget(self.head)
        labels.addWidget(self.detail)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.hide()
        labels.addWidget(self.progress)
        row.addLayout(labels, 1)
        self.later = QPushButton("Позже")
        self.later.clicked.connect(self.dismiss)
        self.install = QPushButton("Обновить")
        self.install.setObjectName("installButton")
        self.install.clicked.connect(self.begin_download)
        row.addWidget(self.later)
        row.addWidget(self.install)
        self.banner.hide()

    def populate_menu(self):
        self.menu.clear()
        self.menu.addAction("Установлена версия " + VERSION).setEnabled(False)
        self.menu.addSeparator()
        if self.release:
            action = self.menu.addAction("↓  Обновить до v" + self.release.version)
            action.triggered.connect(self.begin_download)
            action.setEnabled(not self.is_busy())
        action = self.menu.addAction("↻  Проверить обновления")
        action.triggered.connect(self.check)
        action.setEnabled(not self.is_busy())
        self.menu.addAction("Другие версии", lambda: QDesktopServices.openUrl(QUrl(RELEASES_PAGE)))
        self.menu.addSeparator()
        self.menu.addAction(self.message).setEnabled(False)

    def is_busy(self):
        return self.worker is not None

    def cancel(self):
        if self.worker and self.downloading:
            self.worker.requestInterruption()

    def check(self):
        if self.is_busy():
            return
        self.message = "Проверяю GitHub…"
        self.button.setText("Проверяю обновления…")
        self.start_worker()

    def start_worker(self, release=None):
        self.downloading = release is not None
        self.worker = UpdateWorker(release, self)
        self.worker.result.connect(self.on_result)
        self.worker.failure.connect(self.on_failure)
        self.worker.progress.connect(self.progress.setValue)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def on_result(self, result):
        if self.downloading:
            self.progress.hide()
            self.later.setText("Позже")
            self.install.setEnabled(True)
            answer = QMessageBox.question(
                self.window, "Установщик готов",
                "SHA-256 совпадает с данными GitHub. Закрыть Eidos и запустить установщик? "
                "Если установщик не подписан, Windows может показать предупреждение.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if answer == QMessageBox.StandardButton.Yes:
                try:
                    os.startfile(str(result))
                except OSError as exc:
                    QMessageBox.warning(self.window, "Ошибка запуска", str(exc))
                    return
                self.install_requested.emit()
            else:
                self.show_available()
            return
        self.release = result.available
        if self.release:
            self.message = "Доступна версия " + self.release.version
            self.show_available()
        else:
            self.message = ("Последняя версия v" + result.latest_version) if result.latest_version else "Стабильных релизов пока нет"
            self.button.setText("Обновления  ·  v" + VERSION)
            self.banner.hide()
            QMessageBox.information(self.window, "Обновления Eidos",
                                    self.message + ". Новых обновлений нет.")

    def show_available(self):
        if not self.release:
            return
        self.head.setText("Доступна версия Eidos " + self.release.version)
        summary = next((line.strip(" #*-") for line in self.release.notes.splitlines()
                        if line.strip(" #*-")), "Новая версия готова к установке.")
        self.detail.setText(summary[:180])
        self.progress.hide()
        self.later.setText("Позже")
        self.install.setText("Обновить")
        self.install.setEnabled(True)
        self.button.setText("v" + VERSION + "  ·  Обновить")
        self.banner.show()

    def on_failure(self, message):
        self.message = message
        self.progress.hide()
        self.later.setText("Позже")
        self.install.setEnabled(True)
        self.button.setText("Обновления  ·  v" + VERSION)
        if self.release:
            self.show_available()
        if message != "Загрузка отменена.":
            QMessageBox.warning(self.window, "Обновления Eidos", message)

    def on_finished(self):
        worker = self.worker
        self.worker = None
        self.downloading = False
        worker.deleteLater()

    def dismiss(self):
        if self.downloading:
            self.cancel()
            self.later.setEnabled(False)
        else:
            self.banner.hide()
        if not self.downloading:
            self.later.setEnabled(True)

    def begin_download(self):
        if self.is_busy() or not self.release:
            return
        answer = QMessageBox.question(
            self.window, "Загрузка обновления",
            "Скачать Eidos " + self.release.version + " с GitHub? Размер "
            + str(round(self.release.size / 1024**2)) + " МБ.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.head.setText("Загружаю обновление Eidos")
        self.detail.setText("Файл будет проверен перед запуском.")
        self.progress.setValue(0)
        self.progress.show()
        self.later.setText("Отмена")
        self.later.setEnabled(True)
        self.install.setEnabled(False)
        self.banner.show()
        self.start_worker(self.release)
