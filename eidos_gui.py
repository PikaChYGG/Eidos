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