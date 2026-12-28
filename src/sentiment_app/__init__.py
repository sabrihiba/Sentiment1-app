"""Paquet installable de classification de sentiment."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("sentiment-app")
except PackageNotFoundError:
    __version__ = "1.0.0"  # Exécution depuis les sources, sans installation du paquet.

from sentiment_app.predict import predict

__all__ = ["__version__", "predict"]
