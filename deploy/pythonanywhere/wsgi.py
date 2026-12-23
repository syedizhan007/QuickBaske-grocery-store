"""WSGI adapter for PythonAnywhere's standard web app."""

from a2wsgi import ASGIMiddleware

from deploy.pythonanywhere.app import app

application = ASGIMiddleware(app)
