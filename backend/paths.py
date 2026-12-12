"""Resolução de caminhos (funciona em dev e quando empacotado com PyInstaller)."""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))  # pasta backend/


def _frozen_base():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", _HERE)
    return None


def ps_dir():
    base = _frozen_base()
    return os.path.join(base, "ps") if base else os.path.join(_HERE, "ps")


def frontend_dir():
    base = _frozen_base()
    return os.path.join(base, "frontend") if base else os.path.join(os.path.dirname(_HERE), "frontend")


def resource(name):
    base = _frozen_base()
    return os.path.join(base, name) if base else os.path.join(os.path.dirname(_HERE), name)
