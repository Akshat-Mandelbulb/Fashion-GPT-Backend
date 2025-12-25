"""
Main entry point for Azure App Service deployment.
This file re-exports the app from src.app to ensure compatibility
with Azure's default Gunicorn startup command.
"""

from src.app import app

__all__ = ["app"]
