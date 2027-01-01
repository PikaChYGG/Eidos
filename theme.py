"""Единая тёмная тема для всех окон Eidos."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette


def apply_dark_theme(app):
    app.setStyle("Fusion")
    # Тёмный заголовок окон в Windows (Qt 6.8+).
    hints = app.styleHints()
    if hasattr(hints, "setColorScheme"):
        hints.setColorScheme(Qt.ColorScheme.Dark)

    palette = QPalette()
    role = QPalette.ColorRole
    colors = {
        role.Window: "#100d15",
        role.WindowText: "#e9e1f0",
        role.Base: "#17121e",
        role.AlternateBase: "#1a1421",
        role.Text: "#e9e1f0",
        role.PlaceholderText: "#81758d",
        role.Button: "#24172f",
        role.ButtonText: "#e5c9ff",
        role.ToolTipBase: "#1a1421",
        role.ToolTipText: "#e9e1f0",
        role.Highlight: "#70409a",
        role.HighlightedText: "#ffffff",
        role.Link: "#f790d4",
        role.Light: "#352044",
        role.Midlight: "#2b1c38",
        role.Mid: "#21182b",
        role.Dark: "#0b090e",
        role.Shadow: "#000000",
    }
    for key, value in colors.items():
        palette.setColor(key, QColor(value))
    for key in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, key, QColor("#6f6579"))
    app.setPalette(palette)
