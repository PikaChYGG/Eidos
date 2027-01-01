"""Cloud settings and explicit per-request consent on the GUI thread."""
import json
import threading

from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QLabel, QComboBox,
                               QLineEdit, QPushButton, QDialogButtonBox, QPlainTextEdit)
from app_paths import load_settings
import cloud_client

_bridge = None


class CloudBridge(QObject):
    ask = Signal(object)
    activity = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.ask.connect(self.confirm, Qt.ConnectionType.QueuedConnection)

    @Slot(object)
    def confirm(self, request):
        if request["done"].is_set():
            return
        dialog = QDialog(self.parent())
        dialog.setWindowTitle("Подтвердите отправку в облако")
        dialog.resize(600, 380)
        layout = QVBoxLayout(dialog)
        label = QLabel("Получатель\n" + request["endpoint"] +
                       "\nБудут отправлены только показанные данные. Возможна оплата по тарифу API.")
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        layout.addWidget(label)
        preview = QPlainTextEdit()
        preview.setReadOnly(True)
        preview.setPlainText(json.dumps(request["body"], ensure_ascii=False, indent=2))
        layout.addWidget(preview)
        buttons = QDialogButtonBox()
        send = buttons.addButton("Отправить", QDialogButtonBox.ButtonRole.AcceptRole)
        cancel = buttons.addButton("Отмена", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        cancel.setDefault(True)
        layout.addWidget(buttons)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        if not request["done"].is_set():
            request["approved"] = accepted
            request["done"].set()


def install_bridge(parent, status_callback):
    global _bridge
    _bridge = CloudBridge(parent)
    _bridge.activity.connect(status_callback)


def approve(endpoint, body):
    if _bridge is None:
        return False
    request = {"endpoint": endpoint, "body": body, "done": threading.Event(), "approved": False}
    if QThread.currentThread() == _bridge.thread():
        _bridge.confirm(request)
    else:
        _bridge.ask.emit(request)
        if not request["done"].wait(300):
            request["done"].set()
    return request["approved"]


def activity(state):
    if _bridge is not None:
        _bridge.activity.emit(state)


class CloudSettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Режим ИИ")
        self.setMinimumWidth(530)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        data = load_settings()
        self.mode = QComboBox()
        for value, label in (("local", "Локальный"), ("hybrid", "Гибридный"),
                             ("cloud", "Облачный для диалогов")):
            self.mode.addItem(label, value)
        self.mode.setCurrentIndex(max(0, self.mode.findData(cloud_client.mode())))
        self.endpoint = QLineEdit(data.get("cloud_endpoint") or cloud_client.GROQ_ENDPOINT)
        self.endpoint.setPlaceholderText("https://…/v1")
        self.model = QLineEdit(data.get("cloud_model") or cloud_client.GROQ_MODEL)
        self.model.setPlaceholderText("Имя модели у провайдера")
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Новый ключ или пусто для сохранённого")
        form.addRow("Режим:", self.mode)
        form.addRow("Адрес API:", self.endpoint)
        form.addRow("Модель:", self.model)
        form.addRow("Ключ API:", self.key)
        layout.addLayout(form)
        note = QLabel("Нужен совместимый с OpenAI Chat Completions API. Провайдер может брать плату "
                      "и хранить запросы. Проверьте его условия. Ключ защищён средствами Windows. "
                      "Перед каждой отправкой Eidos покажет содержимое. Экран и файлы автоматически не отправляются.")
        note.setWordWrap(True)
        layout.addWidget(note)
        groq = QPushButton("Groq Free · заполнить профиль")
        groq.clicked.connect(self.fill_groq)
        layout.addWidget(groq)
        groq_help = QLabel(
            'Как подключить Groq Free<br>'
            '1. Войдите в <a href="https://console.groq.com/">Groq Console</a> и откройте '
            '<a href="https://console.groq.com/keys">API Keys</a>.<br>'
            '2. Нажмите Create API Key, задайте имя и скопируйте ключ.<br>'
            '3. Вставьте ключ в поле выше, выберите «Гибридный» и сохраните.<br>'
            'Бесплатный тариф имеет <a href="https://console.groq.com/docs/rate-limits">лимиты</a>. '
            'Включить Zero Data Retention можно в '
            '<a href="https://console.groq.com/docs/your-data">настройках обработки данных</a>.')
        groq_help.setOpenExternalLinks(True)
        groq_help.setWordWrap(True)
        layout.addWidget(groq_help)
        openai = QPushButton("Заполнить для OpenAI")
        openai.clicked.connect(self.fill_openai)
        layout.addWidget(openai)
        preset = QPushButton("Пример адреса OVHcloud (тариф может быть платным)")
        preset.clicked.connect(self.fill_example)
        layout.addWidget(preset)
        self.error = QLabel()
        self.error.setWordWrap(True)
        layout.addWidget(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def fill_groq(self):
        self.endpoint.setText(cloud_client.GROQ_ENDPOINT)
        self.model.setText(cloud_client.GROQ_MODEL)
        self.key.clear()

    def fill_openai(self):
        self.endpoint.setText("https://api.openai.com/v1")
        self.model.setText("gpt-5.4-mini")
        self.key.clear()

    def fill_example(self):
        self.endpoint.setText("https://oai.endpoints.kepler.ai.cloud.ovh.net/v1")
        self.model.setText("Meta-Llama-3_3-70B-Instruct")
        self.key.clear()

    def save(self):
        try:
            cloud_client.save_cloud_config(self.mode.currentData(), self.endpoint.text(),
                                           self.model.text(), self.key.text())
        except (ValueError, RuntimeError, OSError) as exc:
            self.error.setText(str(exc))
            return
        self.key.clear()
        self.accept()
