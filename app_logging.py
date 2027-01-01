"""Application diagnostics without logging conversation content."""
import logging
import sys
import threading
from logging.handlers import RotatingFileHandler
from app_paths import LOGS_DIR

def setup_logging():
    handler = RotatingFileHandler(LOGS_DIR / "app.log", maxBytes=1_000_000,
                                  backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    def uncaught(kind, value, traceback):
        if issubclass(kind, KeyboardInterrupt):
            return sys.__excepthook__(kind, value, traceback)
        logging.getLogger("eidos").critical("Unhandled exception", exc_info=(kind, value, traceback))
    sys.excepthook = uncaught
    def thread_error(args):
        uncaught(args.exc_type, args.exc_value, args.exc_traceback)
    threading.excepthook = thread_error
