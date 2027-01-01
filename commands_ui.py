"""Окно «Мои команды»."""
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
                               QLineEdit, QListWidget, QMessageBox, QPushButton, QVBoxLayout)

import user_commands


class CommandsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Мои команды")
        self.setMinimumSize(520, 420)
        self.commands = user_commands.load()

        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self.select)
        layout.addWidget(self.list)

        form = QFormLayout()
        self.phrase = QLineEdit()
        self.phrase.setPlaceholderText("например: открой игру")
        self.kind = QComboBox()
        for key, label in user_commands.KINDS.items():
            self.kind.addItem(label, key)
        self.value = QLineEdit()
        self.value.setPlaceholderText("адрес сайта, путь к файлу или текст")
        form.addRow("Фраза:", self.phrase)
        form.addRow("Действие:", self.kind)
        form.addRow("Что именно:", self.value)
        layout.addLayout(form)

        row = QHBoxLayout()
        for title, handler in (("Выбрать файл…", self.browse), ("Сохранить", self.add),
                               ("Удалить", self.remove), ("Закрыть", self.accept)):
            button = QPushButton(title)
            button.setAutoDefault(False)
            button.clicked.connect(handler)
            row.addWidget(button)
        layout.addLayout(row)
        self.refresh()

    def refresh(self):
        self.list.clear()
        for phrase in sorted(self.commands):
            self.list.addItem(phrase)

    def select(self, row):
        if row < 0:
            return
        phrase = self.list.item(row).text()
        command = self.commands[phrase]
        self.phrase.setText(phrase)
        self.kind.setCurrentIndex(self.kind.findData(command["kind"]))
        self.value.setText(command["value"])

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите программу или файл")
        if path:
            self.value.setText(path)
            self.kind.setCurrentIndex(self.kind.findData("app"))

    def store(self):
        try:
            user_commands.save(self.commands)
        except OSError as error:
            QMessageBox.warning(self, "Мои команды", f"Не удалось сохранить: {error}")
        self.refresh()

    def add(self):
        phrase = user_commands.normalize(self.phrase.text())
        value = self.value.text().strip()
        if not phrase or not value or phrase in ("да", "нет"):
            QMessageBox.information(self, "Мои команды", "Заполните фразу и действие.")
            return
        self.commands[phrase] = {"kind": self.kind.currentData(), "value": value}
        self.store()

    def remove(self):
        item = self.list.currentItem()
        if item is None:
            return
        answer = QMessageBox.question(self, "Мои команды", f"Удалить команду «{item.text()}»?")
        if answer == QMessageBox.StandardButton.Yes:
            del self.commands[item.text()]
            self.store()
