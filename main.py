import sys, threading, traceback
from PyQt6.QtWidgets import QApplication
from app import FloatingDot

def _excepthook(exc_type, exc_value, exc_tb):
    print("Unhandled exception:", flush=True)
    traceback.print_exception(exc_type, exc_value, exc_tb)
sys.excepthook = _excepthook

def _thread_excepthook(args):
    print(f"Unhandled exception in thread '{args.thread.name}':", flush=True)
    traceback.print_exception(args.exc_type, args.exc_value, args.exc_tb)
threading.excepthook = _thread_excepthook

app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
widget = FloatingDot()
sys.exit(app.exec())
