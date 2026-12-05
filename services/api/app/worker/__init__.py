"""Celery worker package: background jobs for the API.

The worker is a separate container in development (``docker compose up worker``)
and a separate process in production. It shares the API's models and settings but
never serves HTTP.
"""
