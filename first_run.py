"""Setup for the Eidos distribution."""
import json
from pathlib import Path
import requests
from PySide6.QtCore import QThread, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,
                               QComboBox,QCheckBox,QProgressBar,QMessageBox)
from app_paths import MODELS_DIR, load_settings, save_settings

MODELS = {"3b":"qwen2.5:3b", "9b":"qwen3.5:9b-q4_K_M"}
BASE = "http://127.0.0.1:11434"

def whisper_cached():
    root=MODELS_DIR/"whisper"/"models--Systran--faster-whisper-small"/"snapshots"
    return root.exists() and any((p/"model.bin").is_file() and (p/"config.json").is_file()
                                 for p in root.iterdir() if p.is_dir())

def local_session():
    session=requests.Session()
    session.trust_env=False
    return session

def installed_models():
    with local_session() as session:
        response=session.get(BASE+"/api/tags",timeout=2)
        response.raise_for_status()
        return {m.get("name","").casefold() for m in response.json().get("models",[])}

class PullWorker(QThread):
    progress=Signal(str,int)
    result=Signal(bool,str)
    def __init__(self,model,parent=None):
        super().__init__(parent)
        if model not in MODELS.values():
            raise ValueError("Unsupported model")
        self.model=model
    def run(self):
        try:
            with local_session() as session:
                with session.post(BASE+"/api/pull",json={"model":self.model,"stream":True},
                                  stream=True,timeout=(3,60)) as response:
                    response.raise_for_status()
                    success=False
                    for line in response.iter_lines():
                        if self.isInterruptionRequested():
                            self.result.emit(False,"Загрузка отменена.")
                            return
                        if not line: continue
                        item=json.loads(line)
                        if item.get("error"): raise RuntimeError(item["error"])
                        total=item.get("total",0)
                        done=item.get("completed",0)
                        percent=min(100,int(done*100/total)) if total else 0
                        self.progress.emit(str(item.get("status","Загрузка")),percent)
                        success=item.get("status")=="success"
                    if not success: raise RuntimeError("Ollama не подтвердила завершение.")
            self.result.emit(True,"Модель загружена.")
        except Exception as exc:
            self.result.emit(False,str(exc))

class FirstRunDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Первый запуск Eidos")
        self.setMinimumWidth(520)
        self.worker=None
        layout=QVBoxLayout(self)
        title=QLabel("Настройка Eidos")
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(title)
        intro=QLabel("Для ответов нужен локальный сервер Ollama. Голосовой режим использует микрофон и локальную модель распознавания.")
        intro.setWordWrap(True); layout.addWidget(intro)
        self.status=QLabel("Проверяю Ollama…"); self.status.setWordWrap(True); layout.addWidget(self.status)
        row=QHBoxLayout()
        install=QPushButton("Сайт Ollama")
        install.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://ollama.com/download/windows")))
        row.addWidget(install)
        check=QPushButton("Проверить")
        check.clicked.connect(self.check)
        row.addWidget(check); layout.addLayout(row)
        self.model=QComboBox()
        self.model.addItem("Qwen 3B — меньше требований","3b")
        self.model.addItem("Qwen 9B — больше требований","9b")
        self.model.currentIndexChanged.connect(self.check)
        layout.addWidget(self.model)
        self.pull=QPushButton("Скачать выбранную модель через Ollama")
        self.pull.clicked.connect(self.pull_model); layout.addWidget(self.pull)
        self.bar=QProgressBar(); self.bar.hide(); layout.addWidget(self.bar)
        self.voice=QCheckBox("Включить голосовой режим")
        self.voice.setChecked(False); layout.addWidget(self.voice)
        note=QLabel("Для голоса при первом использовании потребуется загрузить Whisper Small (около 500 МБ). Загрузка начнётся только с вашего согласия. Можно включить голос позже.")
        note.setWordWrap(True); layout.addWidget(note)
        self.consent=QCheckBox("Разрешаю загрузку модели распознавания при необходимости")
        self.consent.setEnabled(False); layout.addWidget(self.consent)
        self.voice.toggled.connect(self.consent.setEnabled)
        row=QHBoxLayout()
        self.later=QPushButton("Настроить позже")
        self.later.clicked.connect(self.skip)
        self.finish=QPushButton("Продолжить")
        self.finish.clicked.connect(self.complete)
        row.addWidget(self.later); row.addStretch(); row.addWidget(self.finish); layout.addLayout(row)
        data=load_settings()
        self.model.setCurrentIndex(max(0,self.model.findData(data.get("model_key","3b"))))
        self.voice.setChecked(bool(data.get("voice_enabled",False)))
        self.consent.setChecked(bool(data.get("allow_whisper_download",False)))
        self.check()
    def check(self,*_):
        try:
            models=installed_models()
            present=MODELS[self.model.currentData()].casefold() in models
            self.status.setText("Ollama доступна. "+("Модель установлена." if present else "Выбранная модель ещё не установлена."))
            self.pull.setEnabled(not present and self.worker is None)
        except Exception:
            self.status.setText("Ollama не отвечает. Установите её с официального сайта и запустите.")
            self.pull.setEnabled(False)
    def pull_model(self):
        if self.worker: return
        model=MODELS[self.model.currentData()]
        answer=QMessageBox.question(self,"Загрузка модели",
            f"Скачать {model} через Ollama? Загрузка может занять несколько гигабайт.")
        if answer!=QMessageBox.StandardButton.Yes: return
        self.worker=PullWorker(model,self)
        self.worker.progress.connect(lambda text,p:(self.status.setText(text),self.bar.setValue(p)))
        self.worker.result.connect(self.pull_result)
        self.worker.finished.connect(self.pull_finished)
        self.bar.setValue(0); self.bar.show()
        self.model.setEnabled(False); self.finish.setEnabled(False); self.later.setEnabled(False)
        self.pull.setText("Отменить загрузку")
        self.pull.clicked.disconnect()
        self.pull.clicked.connect(self.cancel_pull)
        self.worker.start()
    def cancel_pull(self):
        if self.worker:
            self.worker.requestInterruption()
            self.pull.setEnabled(False)
            self.status.setText("Отмена загрузки…")
    def pull_result(self,ok,message):
        self.status.setText(message)
    def pull_finished(self):
        self.worker.deleteLater(); self.worker=None
        self.model.setEnabled(True); self.finish.setEnabled(True); self.later.setEnabled(True)
        self.pull.clicked.disconnect()
        self.pull.clicked.connect(self.pull_model)
        self.pull.setText("Скачать выбранную модель через Ollama")
        self.check()
    def closeEvent(self,event):
        if self.worker:
            self.cancel_pull(); event.ignore()
        else: super().closeEvent(event)
    def skip(self):
        self.voice.setChecked(False)
        self.complete()
    def complete(self):
        if self.worker: return
        if self.voice.isChecked() and not whisper_cached() and not self.consent.isChecked():
            QMessageBox.information(self,"Модель речи","Разрешите загрузку или отключите голосовой режим.")
            return
        data=load_settings()
        data.update(model_key=self.model.currentData(),voice_key=data.get("voice_key","dmitri"),
                    voice_enabled=self.voice.isChecked(),
                    allow_whisper_download=self.consent.isChecked() and self.voice.isChecked())
        save_settings(data)
        self.accept()
