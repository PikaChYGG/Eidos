"""Eidos dependency setup wizard."""
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QComboBox, QCheckBox, QProgressBar, QMessageBox)
from app_paths import load_settings, save_settings
from model_profiles import MODEL_LABELS, DEFAULT_MODEL
from dependency_setup import (MODELS, SetupCancelled, installed_models, ollama_ready,
                              whisper_path, prepare_dependencies)


def whisper_cached():
    return whisper_path() is not None


class SetupWorker(QThread):
    progress = Signal(str, int)
    result = Signal(bool, str)

    def __init__(self, key, voice, parent=None):
        super().__init__(parent)
        self.key = key
        self.voice = voice

    def run(self):
        try:
            prepare_dependencies(self.key, self.voice, True, self.progress.emit,
                                 self.isInterruptionRequested)
            self.result.emit(True, "Настройка завершена.")
        except SetupCancelled:
            self.result.emit(False, "Загрузка отменена. Её можно повторить.")
        except Exception as exc:
            self.result.emit(False, str(exc))


class FirstRunDialog(QDialog):
    def __init__(self, parent=None, enable_voice=False):
        super().__init__(parent)
        self.setWindowTitle("Настройка Eidos")
        self.setMinimumWidth(540)
        self.worker = None
        self.can_cancel = True
        self.error = ""
        layout = QVBoxLayout(self)
        title = QLabel("Настройка Eidos")
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(title)
        intro = QLabel("Eidos подготовит локальные модели и при необходимости установит Ollama. "
                       "Выберите модель и голосовой режим.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.model = QComboBox()
        for key, label in MODEL_LABELS.items():
            self.model.addItem(label, key)
        self.model.setMinimumContentsLength(38)
        self.model.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        layout.addWidget(self.model)
        self.voice = QCheckBox("Подготовить голосовой режим (Whisper Small, около 500 МБ)")
        layout.addWidget(self.voice)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.hide()
        layout.addWidget(self.bar)
        self.setup = QPushButton("Настроить автоматически")
        self.setup.clicked.connect(self.begin)
        layout.addWidget(self.setup)
        row = QHBoxLayout()
        self.later = QPushButton("Настроить позже")
        self.later.clicked.connect(self.skip)
        self.finish = QPushButton("Продолжить")
        self.finish.clicked.connect(self.complete)
        row.addWidget(self.later)
        row.addStretch()
        row.addWidget(self.finish)
        layout.addLayout(row)
        data = load_settings()
        self.existing_settings = bool(data)
        self.model.setCurrentIndex(max(0, self.model.findData(data.get("model_key", DEFAULT_MODEL))))
        self.voice.setChecked(enable_voice or bool(data.get("voice_enabled", False)))
        self.model.currentIndexChanged.connect(self.check)
        self.voice.toggled.connect(self.check)
        self.check()

    def check(self, *_):
        if self.worker:
            return
        try:
            ready = ollama_ready()
            present = ready and MODELS[self.model.currentData()].casefold() in installed_models()
            voice_ready = not self.voice.isChecked() or whisper_cached()
            self.status.setText(("Ollama доступна. " if ready else "Ollama не запущена или не установлена. ") +
                                ("Модель готова. " if present else "Нужна выбранная модель. ") +
                                ("Голос готов." if voice_ready and self.voice.isChecked() else
                                 "Для голоса нужна модель речи." if not voice_ready else ""))
            self.finish.setEnabled(bool(present and voice_ready))
            self.setup.setEnabled(not (present and voice_ready))
        except Exception as exc:
            self.status.setText(str(exc))
            self.finish.setEnabled(False)
            self.setup.setEnabled(True)

    def begin(self):
        if self.worker:
            if self.can_cancel:
                self.worker.requestInterruption()
                self.setup.setEnabled(False)
                self.status.setText("Отмена загрузки…")
            return
        answer = QMessageBox.question(
            self, "Разрешение на настройку",
            "Разрешить Eidos скачать выбранную модель через Ollama, при необходимости "
            "установить Ollama с официального сайта и загрузить модель речи, если включён голос? "
            "Ollama может потребовать ещё около 2 ГБ. Загрузка займёт время.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.error = ""
        self.can_cancel = True
        self.worker = SetupWorker(self.model.currentData(), self.voice.isChecked(), self)
        self.worker.progress.connect(self.on_progress)
        self.worker.result.connect(self.on_result)
        self.worker.finished.connect(self.on_finished)
        self.model.setEnabled(False)
        self.voice.setEnabled(False)
        self.later.setEnabled(False)
        self.finish.setEnabled(False)
        self.setup.setText("Отменить загрузку")
        self.bar.show()
        self.bar.setRange(0, 0)
        self.worker.start()

    def on_progress(self, message, percent):
        self.status.setText(message)
        self.can_cancel = percent != -2
        self.setup.setEnabled(self.can_cancel)
        if percent < 0:
            self.bar.setRange(0, 0)
        else:
            self.bar.setRange(0, 100)
            self.bar.setValue(percent)

    def on_result(self, ok, message):
        self.error = "" if ok else message
        self.status.setText(message)

    def on_finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.can_cancel = True
        self.model.setEnabled(True)
        self.voice.setEnabled(True)
        self.later.setEnabled(True)
        self.setup.setText("Настроить автоматически")
        self.bar.hide()
        message = self.error
        self.check()
        if message:
            self.status.setText(message)

    def reject(self):
        if self.worker:
            if self.can_cancel:
                self.begin()
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker:
            self.reject()
            event.ignore()
        else:
            super().closeEvent(event)

    def skip(self):
        if self.worker:
            return
        if self.existing_settings:
            self.reject()
            return
        data = load_settings()
        data.update(model_key=self.model.currentData(), voice_enabled=False,
                    allow_whisper_download=False)
        save_settings(data)
        self.accept()

    def complete(self):
        if self.worker:
            return
        self.check()
        if not self.finish.isEnabled():
            return
        data = load_settings()
        data.update(model_key=self.model.currentData(), voice_key=data.get("voice_key", "dmitri"),
                    voice_enabled=self.voice.isChecked(), allow_whisper_download=False,
                    manage_ollama=True)
        save_settings(data)
        self.accept()
