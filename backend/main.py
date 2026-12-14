"""ASGI entrypoint for hosts that expect ``main:app``.

Use either of these from the ``backend/`` directory:

    uvicorn main:app --reload --port 8000
    uvicorn app.main:app --reload --port 8000
"""

from app.main import app

__all__ = ["app"]
