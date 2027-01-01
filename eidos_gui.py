
import sys
import math

from PySide6.QtCore import Qt, QTimer, QThread, Signal, QPointF, QRectF
from PySide6.QtGui import (
    QColor, QPainter, QRadialGradient, QPen,
    QFont, QPainterPath, QIcon, QPixmap
)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QFrame, QLineEdit, QScrollArea,
    QDialog, QComboBox, QFileDialog, QMessageBox, QFormLayout, QSlider, QSystemTrayIcon, QMenu
)

from voice_engine import VoiceWorker
from brain import ask_eidos, get_available_models, set_model
from speak import speak
from tray_ui import VoiceIndicator, tray_icon
from settings_store import (get_model_key, get_voice_key, set_voice_key, get_voice_settings,
                            get_microphone_device, set_microphone_device)
from model_profiles import MODEL_LABELS
from app_paths import load_settings, save_settings, workspace_dir, resource_path
from update_ui import UpdateControls
import cloud_client
from cloud_ui import CloudSettingsDialog, install_bridge


# ==========================================
# ПОТОК ТЕКСТОВОГО ЧАТА
# ==========================================

class TextWorker(QThread):
    answer_ready = Signal(str)
    search_status = Signal(bool)
    error = Signal(str)

    def __init__(self, text):
        super().__init__()
        self.text = text

    def run(self):
        try:
            answer = ask_eidos(self.text, self.search_status.emit)

            if not answer:
                answer = "Не удалось сформировать ответ."

            answer = str(answer)
            self.answer_ready.emit(answer)
            speak(answer)

        except Exception as exc:
            self.error.emit(str(exc))


# ==========================================
# ГОЛОГРАММА EIDOS
# ==========================================

class Hologram(QWidget):

    def __init__(self):
        super().__init__()

        self.phase = 0
        self.state = "idle"

        self.setMinimumSize(220, 220)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(30)

    def animate(self):
        # Голограмма движется даже в режиме ожидания.
        self.phase += 1
        self.update()

    def set_state(self, state):
        self.state = state
        self.update()

    def paintEvent(self, event):

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx = self.width() / 2
        cy = self.height() / 2
        t = self.phase

        if self.state == "listening":
            power = 1.45
            speed = 1.8
        elif self.state == "thinking":
            power = 1.15
            speed = 2.4
        elif self.state == "speaking":
            power = 1.8
            speed = 3.0
        else:
            power = 0.3
            speed = 0.45

        pulse = math.sin(t * 0.045 * speed)

        base_radius = min(
            self.width(),
            self.height()
        ) * 0.37

        gradient = QRadialGradient(
            cx, cy, base_radius * 1.7
        )

        gradient.setColorAt(0.0, QColor(145, 65, 220, 55))
        gradient.setColorAt(0.35, QColor(105, 45, 165, 35))
        gradient.setColorAt(0.75, QColor(75, 30, 115, 12))
        gradient.setColorAt(1.0, QColor(40, 15, 65, 0))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)

        painter.drawEllipse(
            QPointF(cx, cy),
            base_radius * 1.7,
            base_radius * 1.7
        )

        painter.setBrush(Qt.BrushStyle.NoBrush)

        # Внешние кольца

        for layer in range(3):

            path = QPainterPath()
            points = 180

            layer_radius = base_radius * (
                1.08 + layer * 0.045
            )

            for i in range(points + 1):

                angle = 2 * math.pi * i / points

                wave1 = math.sin(
                    angle * 7 + t * 0.025 * speed + layer
                ) * 3.0 * power

                wave2 = math.sin(
                    angle * 13 - t * 0.018 * speed
                ) * 1.8 * power

                wave3 = math.sin(
                    angle * 21 + t * 0.012
                ) * 0.9 * power

                radius = layer_radius + wave1 + wave2 + wave3

                x = cx + math.cos(angle) * radius
                y = cy + math.sin(angle) * radius

                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)

            path.closeSubpath()

            alpha = 115 - layer * 28

            painter.setPen(
                QPen(
                    QColor(177, 105, 235, alpha),
                    1.5 if layer == 0 else 0.8
                )
            )

            painter.drawPath(path)

        # Внутренние окружности

        for i in range(4):

            radius = base_radius * (0.42 + i * 0.145)
            rotation = t * (0.3 + i * 0.12) * speed

            painter.save()
            painter.translate(cx, cy)
            painter.rotate(rotation)

            painter.setPen(
                QPen(
                    QColor(190, 130, 245, 90 - i * 12),
                    1.1
                )
            )

            painter.drawEllipse(
                QPointF(0, 0),
                radius,
                radius
            )

            painter.setPen(
                QPen(
                    QColor(218, 180, 255, 190),
                    2.2
                )
            )

            painter.drawArc(
                int(-radius),
                int(-radius),
                int(radius * 2),
                int(radius * 2),
                20 * 16,
                65 * 16
            )

            painter.drawArc(
                int(-radius),
                int(-radius),
                int(radius * 2),
                int(radius * 2),
                190 * 16,
                38 * 16
            )

            painter.restore()

        # Энергетическое ядро

        core_radius = base_radius * (
            0.28 + 0.025 * pulse * power
        )

        core_gradient = QRadialGradient(
            cx, cy, core_radius * 1.7
        )

        core_gradient.setColorAt(0.0, QColor(225, 190, 255, 100))
        core_gradient.setColorAt(0.35, QColor(155, 85, 220, 75))
        core_gradient.setColorAt(1.0, QColor(85, 35, 130, 0))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(core_gradient)

        painter.drawEllipse(
            QPointF(cx, cy),
            core_radius * 1.7,
            core_radius * 1.7
        )

        painter.setBrush(Qt.BrushStyle.NoBrush)

        # Частицы

        for i in range(32):

            angle = i * 137.5 + t * 0.8 * speed

            distance = base_radius * (
                0.15 + (i % 7) * 0.045
            )

            x = cx + math.cos(math.radians(angle)) * distance
            y = cy + math.sin(math.radians(angle)) * distance

            alpha = 100 + int(
                90 * math.sin(t * 0.07 + i)
            )

            alpha = max(20, min(190, alpha))

            painter.setPen(
                QPen(
                    QColor(210, 165, 255, alpha),
                    2
                )
            )

            painter.drawPoint(QPointF(x, y))

        # Надпись

        font = QFont("Segoe UI", 11)
        font.setBold(True)
        font.setLetterSpacing(
            QFont.SpacingType.AbsoluteSpacing,
            2
        )

        painter.setFont(font)

        text = "Eidos"
        text_width = painter.fontMetrics().horizontalAdvance(text)

        glitch = int(math.sin(t * 0.25) * 2.0)

        painter.setPen(QColor(150, 90, 205, 65))

        painter.drawText(
            int(cx - text_width / 2 + glitch + 2),
            int(cy + 6),
            text
        )

        painter.setPen(QColor(220, 190, 255, 230))

        painter.drawText(
            int(cx - text_width / 2),
            int(cy + 4),
            text
        )

        # Keep the scanning line clear of the central wordmark.
        scan_y = cy + math.sin(t * 0.025) * base_radius * 0.65
        painter.setPen(QPen(QColor(185, 125, 235, 45), 1))
        clear = base_radius * 0.55
        dy = scan_y - cy
        gap = math.sqrt(max(0, clear * clear - dy * dy))
        painter.drawLine(QPointF(cx - base_radius * 0.9, scan_y), QPointF(cx - gap, scan_y))
        painter.drawLine(QPointF(cx + gap, scan_y), QPointF(cx + base_radius * 0.9, scan_y))

        painter.end()


# ==========================================
# ГЛАВНОЕ ОКНО
# ==========================================

class EidosWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Eidos")
        self.setWindowIcon(QIcon(str(resource_path("assets", "Eidos.png"))))
        self.resize(1100, 720)
        self.setMinimumSize(850, 580)

        self.worker = None
        self.text_worker = None
        self._quitting = False
        self.overlay = VoiceIndicator()
        self.tray = None


        self.setStyleSheet("""
            QMainWindow, QWidget#root {
                background-color: #0b090e;
            }
            QWidget {
                color: #e9e1f0;
                font-family: Segoe UI;
                font-size: 14px;
            }

            QFrame#sidebar {
                background-color: #100d15;
                border: 1px solid #21182b;
                border-radius: 18px;
            }

            QFrame#chatpanel {
                background-color: #100d15;
                border: 1px solid #21182b;
                border-radius: 18px;
            }

            QLabel#brand {
                color: #c18bea;
                font-size: 25px;
                font-weight: bold;
                letter-spacing: 5px;
            }

            QLabel#muted {
                color: #81758d;
                font-size: 12px;
            }

            QLabel#status {
                color: #b78cdb;
                font-size: 13px;
            }

            QLineEdit {
                background: #17121e;
                border: 1px solid #382448;
                border-radius: 12px;
                padding: 13px;
                color: white;
            }

            QPushButton {
                background: #24172f;
                color: #e5c9ff;
                border: 1px solid #593777;
                border-radius: 11px;
                padding: 11px 18px;
            }

            QPushButton:hover {
                background: #352044;
                border-color: #9863c2;
            }

            QPushButton#send {
                background: #70409a;
                color: white;
                border: none;
            }

            QPushButton#updateButton, QPushButton#installButton {
                color: #190d25; font-weight: bold; border: none; border-radius: 14px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #b979ff, stop:0.55 #f07acb, stop:1 #ff87b1);
                padding: 10px 14px;
            }
            QPushButton#updateButton:hover, QPushButton#installButton:hover {
                background: #f5a2e3;
            }
            QFrame#updateBanner {
                border: 1px solid #713c70; border-radius: 14px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #30162f, stop:0.6 #21152f, stop:1 #17233c);
            }
            QLabel#updateHead { color: #ffb1e2; font-weight: bold; font-size: 15px; }
            QLabel#updateDetail { color: #c2acd8; font-size: 12px; }
            QProgressBar { background: #171020; border: 1px solid #624579; border-radius: 5px;
                           text-align: center; color: white; }
            QProgressBar::chunk { background: #c46cf0; border-radius: 4px; }

            QScrollArea, QWidget#chatMessages, QWidget#chatViewport {
                border: none;
                background: #0e0b13;
            }
            QWidget#chatMessages { border-radius: 12px; }
        """)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)

        main = QHBoxLayout(root)
        main.setContentsMargins(18, 18, 18, 18)
        main.setSpacing(16)

        # ==================================
        # ЛЕВАЯ ПАНЕЛЬ
        # ==================================

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(270)

        left = QVBoxLayout(sidebar)
        left.setContentsMargins(20, 24, 20, 20)
        left.setSpacing(14)

        brand = QLabel("Eidos")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("PERSONAL ASSISTANT")
        subtitle.setObjectName("muted")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.hologram = Hologram()

        self.status = QLabel("● ЗАПУСКАЮ СИСТЕМУ")
        self.status.setObjectName("status")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.mic_button = QPushButton("Включить голос")
        self.mic_button.clicked.connect(self.toggle_voice)

        self.settings_button = QPushButton("Настройки")
        self.settings_button.clicked.connect(self.open_settings)
        self.about_button = QPushButton("О программе")
        self.about_button.clicked.connect(self.show_about)

        brand_row = QHBoxLayout()
        brand_row.addStretch()
        brand_icon = QLabel()
        brand_icon.setPixmap(QPixmap(str(resource_path("assets", "Eidos.png"))).scaled(
            32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        brand_row.addWidget(brand_icon)
        brand_row.addWidget(brand)
        brand_row.addStretch()
        left.addLayout(brand_row)
        left.addWidget(subtitle)
        left.addStretch()
        left.addWidget(self.hologram)
        left.addWidget(self.status)
        left.addStretch()
        left.addWidget(self.mic_button)
        left.addWidget(self.settings_button)
        left.addWidget(self.about_button)
        self.updates = UpdateControls(self)
        self.updates.install_requested.connect(self.quit_from_tray)
        left.addWidget(self.updates.button)

        # ==================================
        # ПРАВАЯ ПАНЕЛЬ
        # ==================================

        chat = QFrame()
        chat.setObjectName("chatpanel")

        right = QVBoxLayout(chat)
        right.setContentsMargins(22, 22, 22, 20)
        right.setSpacing(14)

        header = QHBoxLayout()

        title = QLabel("Рабочее пространство")
        title.setStyleSheet(
            "font-size: 19px; font-weight: 600;"
        )

        self.connection = QLabel("● ЛОКАЛЬНЫЙ РЕЖИМ")
        self.connection.setObjectName("muted")
        install_bridge(self, self.set_cloud_status)
        self.set_cloud_status("idle")

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.connection)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.viewport().setObjectName("chatViewport")

        self.messages = QWidget()
        self.messages.setObjectName("chatMessages")

        self.message_layout = QVBoxLayout(self.messages)
        self.message_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop
        )
        self.message_layout.setSpacing(12)

        self.scroll.setWidget(self.messages)

        input_row = QHBoxLayout()

        self.input = QLineEdit()
        self.input.setPlaceholderText(
            "Напишите сообщение Eidos..."
        )
        self.input.returnPressed.connect(self.send_message)

        send = QPushButton("Отправить")
        send.setObjectName("send")
        send.clicked.connect(self.send_message)

        input_row.addWidget(self.input)
        input_row.addWidget(send)

        right.addWidget(self.updates.banner)
        right.addLayout(header)
        right.addWidget(self.scroll, 1)
        right.addLayout(input_row)

        main.addWidget(sidebar)
        main.addWidget(chat, 1)


        self.add_message(
            "Eidos",
            "Добрый вечер, Босс. Системы запущены. "
            "По умолчанию работаю локально."
        )

        # Автоматический запуск голосового модуля.

        self.setup_tray()
        if load_settings().get("voice_enabled", True):
            QTimer.singleShot(500, self.start_voice)

    def setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(tray_icon(), self)
        self.tray.setToolTip("Eidos")
        menu = QMenu(self)
        menu.addAction("Открыть Eidos", self.restore_window)
        menu.addAction("Включить / выключить голос", self.toggle_voice)
        menu.addSeparator()
        menu.addAction("Выход", self.quit_from_tray)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.tray_activated)
        self.tray.show()

    def tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.restore_window()

    def restore_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_from_tray(self):
        if self._quitting:
            return
        self._quitting = True
        self.updates.cancel()
        self.overlay.dismiss()
        self.hide()
        if self.tray:
            self.tray.setToolTip("Eidos — завершение работы")
        if self.worker and self.worker.isRunning():
            self.worker.stop()
        self.finish_shutdown()

    def finish_shutdown(self):
        workers = (self.worker, self.text_worker)
        if self.updates.is_busy() or any(w is not None and w.isRunning() for w in workers):
            QTimer.singleShot(100, self.finish_shutdown)
            return
        if self.tray:
            self.tray.hide()
        self.close()
        QApplication.quit()

    def changeEvent(self, event):
        super().changeEvent(event)
        if (event.type() == event.Type.WindowStateChange and self.isMinimized()
                and getattr(self, "tray", None) and not self._quitting):
            QTimer.singleShot(0, self.hide)


    def set_cloud_status(self, state):
        if state in ("waiting", "sending"):
            self.connection.setText("● ОБЛАЧНЫЙ ИИ")
            self.connection.setStyleSheet("color: #ec9bff; font-weight: bold;")
            if self.tray:
                self.tray.setToolTip("Eidos · Облачный ИИ")
                if state == "sending":
                    self.tray.showMessage("Eidos · Облачный ИИ", "Запрос отправляется в облако.",
                                          QSystemTrayIcon.MessageIcon.Information, 2500)
        else:
            labels = {"local": "● ЛОКАЛЬНЫЙ РЕЖИМ", "hybrid": "● ГИБРИДНЫЙ РЕЖИМ",
                      "cloud": "● ОБЛАЧНЫЙ РЕЖИМ"}
            self.connection.setText(labels[cloud_client.mode()])
            self.connection.setStyleSheet("")
            if self.tray:
                self.tray.setToolTip("Eidos")

    def set_search_status(self, searching):
        if searching:
            self.connection.setText("● ПОИСК В ИНТЕРНЕТЕ")
        else:
            self.set_cloud_status("idle")

    # ======================================
    # НАСТРОЙКИ МОДЕЛИ И WORKSPACE
    # ======================================

    def show_about(self):
        from app_version import VERSION
        dialog = QDialog(self)
        dialog.setWindowTitle("О программе Eidos")
        dialog.setMinimumWidth(340)
        dialog.setStyleSheet(self.styleSheet())
        layout = QVBoxLayout(dialog)
        title = QLabel("Eidos  ·  v" + VERSION)
        title.setStyleSheet("font-size: 22px; color: #e6a1ff; font-weight: bold;")
        layout.addWidget(title)
        layout.addWidget(QLabel("Автор Eidos  ·  Skotchiks"))
        channel = QLabel('<a style="color:#f790d4" href="https://www.youtube.com/@Skotchiks">YouTube · Skotchiks</a>')
        channel.setOpenExternalLinks(True)
        layout.addWidget(channel)
        close = QPushButton("Закрыть")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()

    def open_settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Настройки Eidos")
        dialog.setMinimumWidth(460)
        dialog.setStyleSheet(self.styleSheet())
        layout = QVBoxLayout(dialog)
        form = QFormLayout()

        model_combo = QComboBox()
        for key, label in MODEL_LABELS.items():
            model_combo.addItem(label, key)
        model_combo.setMinimumContentsLength(38)
        model_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        current_key = get_model_key()
        model_combo.setCurrentIndex(max(0, model_combo.findData(current_key)))
        form.addRow("Локальная модель:", model_combo)

        voice_combo = QComboBox()
        voice_combo.addItem("Dmitri — альтернативный", "dmitri")
        voice_combo.addItem("Denis — альтернативный", "denis")
        current_voice = get_voice_key()
        voice_combo.setCurrentIndex(max(0, voice_combo.findData(current_voice)))
        form.addRow("Голос озвучивания:", voice_combo)

        # Microphone selector is embedded into the existing form to preserve
        # the current dialog layout and visual style.
        mic_row = QHBoxLayout()
        mic_combo = QComboBox()
        mic_combo.setMinimumContentsLength(30)
        mic_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        mic_combo.addItem("По умолчанию Windows", None)
        try:
            import sounddevice as sd
            for device_index, device_info in enumerate(sd.query_devices()):
                if int(device_info.get("max_input_channels", 0)) > 0:
                    name = str(device_info.get("name", f"Устройство {device_index}"))
                    mic_combo.addItem(name, device_index)
        except Exception as exc:
            mic_combo.setToolTip(f"Не удалось получить список микрофонов: {exc}")
        current_mic = get_microphone_device()
        mic_index = mic_combo.findData(current_mic)
        mic_combo.setCurrentIndex(mic_index if mic_index >= 0 else 0)
        mic_refresh = QPushButton("↻")
        mic_refresh.setToolTip("Обновить список микрофонов")
        mic_refresh.setFixedWidth(42)
        def refresh_microphones():
            previous = mic_combo.currentData()
            mic_combo.blockSignals(True)
            mic_combo.clear()
            mic_combo.addItem("По умолчанию Windows", None)
            try:
                import sounddevice as sd
                for device_index, device_info in enumerate(sd.query_devices()):
                    if int(device_info.get("max_input_channels", 0)) > 0:
                        mic_combo.addItem(str(device_info.get("name", f"Устройство {device_index}")), device_index)
            except Exception as exc:
                QMessageBox.warning(dialog, "Микрофоны", f"Не удалось получить список устройств:\n{exc}")
            restored = mic_combo.findData(previous)
            mic_combo.setCurrentIndex(restored if restored >= 0 else 0)
            mic_combo.blockSignals(False)
        mic_refresh.clicked.connect(refresh_microphones)
        mic_row.addWidget(mic_combo, 1)
        mic_row.addWidget(mic_refresh)
        form.addRow("Микрофон:", mic_row)

        preview_voice = QPushButton("Прослушать выбранный голос")
        form.addRow("", preview_voice)

        voice_options = get_voice_settings()
        sliders = {}
        for key, label, default, low, high in (
            ("speed", "Скорость речи", 100, 70, 150),
            ("pitch", "Высота голоса", 70, 70, 130),
            ("volume", "Громкость", 100, 0, 100),
            ("robot", "Роботизация", 30, 0, 100),
        ):
            row = QHBoxLayout()
            slider = QSlider(Qt.Horizontal)
            slider.setRange(low, high)
            default_value = default / 100 if key in ("speed", "pitch") else default
            try:
                value = float(voice_options.get(key, default_value))
                slider.setValue(round(value * 100) if key in ("speed", "pitch") else round(value))
            except (TypeError, ValueError):
                slider.setValue(default)
            label_value = QLabel(str(slider.value()) + "%")
            slider.valueChanged.connect(lambda value, target=label_value: target.setText(str(value) + "%"))
            row.addWidget(slider, 1)
            row.addWidget(label_value)
            form.addRow(label + ":", row)
            sliders[key] = slider

        def current_voice_options():
            return {key: (slider.value() / 100 if key in ("speed", "pitch") else slider.value())
                    for key, slider in sliders.items()}

        def preview_selected_voice():
            import threading
            options = current_voice_options()
            key = voice_combo.currentData()
            threading.Thread(target=speak, args=("Здравствуйте, Босс. Это голос Эйдоса.", key, options), daemon=True).start()

        preview_voice.clicked.connect(preview_selected_voice)

        workspace_row = QHBoxLayout()
        workspace_label = QLabel(str(workspace_dir()))
        workspace_label.setWordWrap(True)
        choose_workspace = QPushButton("Выбрать…")
        workspace_row.addWidget(workspace_label, 1)
        workspace_row.addWidget(choose_workspace)
        form.addRow("Рабочая папка:", workspace_row)
        layout.addLayout(form)

        # Restore the existing custom-commands entry point in Settings.
        from commands_ui import CommandsDialog
        commands_button = QPushButton("Мои команды…")
        commands_button.setAutoDefault(False)
        commands_button.clicked.connect(lambda: CommandsDialog(dialog).exec())
        layout.addWidget(commands_button)

        cloud_settings = QPushButton("Режим ИИ и облако…")
        cloud_settings.clicked.connect(lambda: open_cloud_settings())
        layout.addWidget(cloud_settings)

        def open_cloud_settings():
            if CloudSettingsDialog(dialog).exec():
                self.set_cloud_status("idle")

        def choose_folder():
            selected = QFileDialog.getExistingDirectory(
                dialog, "Выберите рабочую папку Eidos", workspace_label.text()
            )
            if selected:
                workspace_label.setText(selected)

        choose_workspace.clicked.connect(choose_folder)

        hint = QLabel(
            "Модель можно переключить только если она уже установлена в Ollama. "
            "Голос применяется к следующим ответам. Новая рабочая папка — после перезапуска."
        )
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        layout.addWidget(hint)

        buttons = QHBoxLayout()
        refresh = QPushButton("Проверить Ollama")
        save = QPushButton("Сохранить")
        cancel = QPushButton("Закрыть")
        setup = QPushButton("Настроить модели…")
        buttons.addWidget(setup)
        buttons.addWidget(refresh)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

        def check_ollama():
            available = get_available_models()
            installed_names = ", ".join(available.values()) or "не найдены"
            QMessageBox.information(
                dialog, "Проверка Ollama",
                "Доступные модели Eidos:\n" + installed_names
            )

        def save_settings_from_dialog():
            selected_key = model_combo.currentData()
            if selected_key != get_model_key():
                if not set_model(selected_key):
                    QMessageBox.warning(
                        dialog, "Модель недоступна",
                        "Не удалось переключить модель. Проверьте, что Ollama запущена "
                        "и нужная модель установлена."
                    )
                    return
            set_voice_key(voice_combo.currentData())
            old_mic = get_microphone_device()
            new_mic = mic_combo.currentData()
            set_microphone_device(new_mic)
            data = load_settings()
            data["workspace"] = workspace_label.text()
            data["voice"] = current_voice_options()
            save_settings(data)
            restart_note = ""
            if old_mic != new_mic and self.worker is not None and self.worker.isRunning():
                # Restart the voice worker after its current audio stream closes.
                self.worker.finished.connect(lambda: QTimer.singleShot(400, self.start_voice))
                self.worker.stop()
                restart_note = " Голосовой модуль будет перезапущен с новым микрофоном."
            elif old_mic != new_mic:
                restart_note = " Новый микрофон будет использован при следующем включении голоса."
            QMessageBox.information(
                dialog, "Настройки сохранены",
                "Настройки сохранены." + restart_note +
                (" Если менялась рабочая папка, перезапустите Eidos для её применения." if workspace_label.text() != str(workspace_dir()) else "")
            )
            dialog.accept()

        def configure_models():
            from first_run import FirstRunDialog
            setup_dialog = FirstRunDialog(dialog)
            if setup_dialog.exec():
                set_model(get_model_key())
                model_combo.setCurrentIndex(max(0, model_combo.findData(get_model_key())))

        setup.clicked.connect(configure_models)
        refresh.clicked.connect(check_ollama)
        save.clicked.connect(save_settings_from_dialog)
        cancel.clicked.connect(dialog.reject)
        dialog.exec()

    # ======================================
    # СООБЩЕНИЯ
    # ======================================

    def add_message(self, sender, message):

        label = QLabel(f"{sender}\n{message}")
        label.setWordWrap(True)

        label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        label.setStyleSheet("""
            QLabel {
                background: #1a1421;
                border: 1px solid #30203e;
                border-radius: 12px;
                padding: 13px;
                color: #e9e1f0;
            }
        """)

        self.message_layout.addWidget(label)

        QTimer.singleShot(
            50,
            lambda: self.scroll.verticalScrollBar().setValue(
                self.scroll.verticalScrollBar().maximum()
            )
        )

    # ======================================
    # СОСТОЯНИЕ ГОЛОГРАММЫ
    # ======================================

    def update_status(self, text):
        captions = {
            "Eidos АКТИВИРОВАН": "Слушаю",
            "СЛУШАЮ ВАС": "Слушаю",
            "РАСПОЗНАЮ РЕЧЬ": "Распознаю",
            "QWEN ДУМАЕТ": "Думаю",
            "ОЗВУЧИВАЮ ОТВЕТ": "Говорю",
        }
        if text in captions:
            self.overlay.present(captions[text])
        else:
            self.overlay.dismiss()


        self.status.setText("● " + text)

        if "ОЗВУЧИВАЮ" in text:
            self.hologram.set_state("speaking")

        elif "ДУМАЕТ" in text or "РАСПОЗНАЮ" in text:
            self.hologram.set_state("thinking")

        elif "СЛУШАЮ" in text or "АКТИВИРОВАН" in text:
            self.hologram.set_state("listening")

        else:
            self.hologram.set_state("idle")

    # ======================================
    # ГОЛОС
    # ======================================

    def start_voice(self):
        from first_run import FirstRunDialog, whisper_cached
        if not whisper_cached():
            if not FirstRunDialog(self, enable_voice=True).exec() or not whisper_cached():
                return
        data = load_settings()
        data["voice_enabled"] = True
        save_settings(data)

        if self.worker is not None and self.worker.isRunning():
            return

        self.worker = VoiceWorker()

        self.worker.message.connect(self.add_message)
        self.worker.status.connect(self.update_status)
        self.worker.search_status.connect(self.set_search_status)
        self.worker.audio_level.connect(self.overlay.set_level)
        self.worker.error.connect(self.show_error)
        self.worker.finished.connect(self.voice_finished)

        self.mic_button.setText("Выключить голос")
        self.mic_button.setEnabled(True)

        self.update_status("ЗАПУСКАЮ ГОЛОС")

        self.worker.start()

    def stop_voice(self):

        if self.worker is None or not self.worker.isRunning():
            return

        self.mic_button.setEnabled(False)
        self.mic_button.setText("ОСТАНОВКА...")

        self.update_status("ОСТАНАВЛИВАЮ")

        self.worker.stop()
        data = load_settings()
        data["voice_enabled"] = False
        save_settings(data)

    def toggle_voice(self):

        if self.worker is not None and self.worker.isRunning():
            self.stop_voice()
        else:
            self.start_voice()

    def voice_finished(self):

        self.mic_button.setEnabled(True)
        self.mic_button.setText("Включить голос")

        self.update_status("ГОЛОС ВЫКЛЮЧЕН")

    def show_error(self, error):

        self.add_message("ОШИБКА", error)
        self.update_status("ОШИБКА")

        self.mic_button.setText("Повторить запуск")

    # ======================================
    # ТЕКСТОВЫЙ ЧАТ
    # ======================================

    def send_message(self):

        message = self.input.text().strip()

        if not message:
            return

        if (
            self.text_worker is not None
            and self.text_worker.isRunning()
        ):
            return

        self.input.clear()
        self.add_message("ВЫ", message)

        self.text_worker = TextWorker(message)

        self.text_worker.answer_ready.connect(
            self.text_answer
        )

        self.text_worker.error.connect(
            self.text_error
        )

        self.text_worker.search_status.connect(self.set_search_status)
        self.text_worker.start()

    def text_answer(self, answer):
        self.add_message("Eidos", answer)

    def text_error(self, error):
        self.add_message("ОШИБКА", error)

    # ======================================
    # ЗАКРЫТИЕ
    # ======================================

    def closeEvent(self, event):
        if self.tray and not self._quitting:
            event.ignore()
            self.hide()
            return
        self.overlay.dismiss()
        self.updates.cancel()
        if self.updates.is_busy():
            event.ignore()
            self.quit_from_tray()
            return

        if self.worker is not None and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()

        if (
            self.text_worker is not None
            and self.text_worker.isRunning()
        ):
            self.text_worker.wait()

        event.accept()


# ==========================================
# ЗАПУСК
# ==========================================

if __name__ == "__main__":

    app = QApplication(sys.argv)
    from theme import apply_dark_theme
    apply_dark_theme(app)

    window = EidosWindow()
    window.show()

    sys.exit(app.exec())
