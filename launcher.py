"""Точка входа Eidos."""
import hashlib
import logging
import sys
import os
# Use the standard PortAudio build included with Eidos.
os.environ.pop('SD_ENABLE_ASIO', None)
import time
from PySide6.QtGui import QIcon
from PySide6.QtCore import QLockFile
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication
from app_paths import APP_DATA, SETTINGS_FILE, resource_path
from app_logging import setup_logging

def notify_existing(name):
    for _ in range(30):
        socket = QLocalSocket()
        socket.connectToServer(name)
        if socket.waitForConnected(100):
            socket.write(b"SHOW")
            socket.flush()
            socket.waitForBytesWritten(500)
            socket.disconnectFromServer()
            return True
        time.sleep(0.1)
    return False

def main():
    if "--recognition-test" in sys.argv:
        from self_test import run
        index = sys.argv.index("--recognition-test")
        if index + 1 >= len(sys.argv):
            return 2
        return run(sys.argv[index + 1])
    if "--self-test" in sys.argv:
        from self_test import run
        return run()
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Eidos.Desktop")
        except (AttributeError, OSError):
            pass
    app = QApplication(sys.argv)
    from theme import apply_dark_theme
    apply_dark_theme(app)
    app.setWindowIcon(QIcon(str(resource_path("assets", "Eidos.png"))))
    app.setApplicationName("Eidos")
    app.setOrganizationName("Eidos")
    app.setQuitOnLastWindowClosed(False)
    setup_logging()
    name = "Eidos-" + hashlib.sha256(str(APP_DATA.resolve()).lower().encode()).hexdigest()[:20]
    lock = QLockFile(str(APP_DATA / "instance.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        if not notify_existing(name):
            logging.error("Existing instance did not respond")
            return 1
        return 0
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    QLocalServer.removeServer(name)
    if not server.listen(name):
        logging.error("Cannot listen for instance requests: %s", server.errorString())
        lock.unlock()
        return 1
    if not SETTINGS_FILE.exists():
        from first_run import FirstRunDialog
        if not FirstRunDialog().exec():
            server.close()
            lock.unlock()
            return 0
    import threading
    from dependency_setup import start_if_configured
    threading.Thread(target=start_if_configured, daemon=True).start()
    from eidos_gui import EidosWindow
    window = EidosWindow()
    def accept_connections():
        while server.hasPendingConnections():
            socket = server.nextPendingConnection()
            def receive(sock=socket):
                if bytes(sock.readAll()).startswith(b"SHOW"):
                    window.restore_window()
                sock.disconnectFromServer()
            socket.readyRead.connect(receive)
            socket.disconnected.connect(socket.deleteLater)
            if socket.bytesAvailable():
                receive()
    server.newConnection.connect(accept_connections)
    if "--show" in sys.argv or not window.tray:
        window.show()
    result = app.exec()
    server.close()
    lock.unlock()
    return result

if __name__ == "__main__":
    raise SystemExit(main())
