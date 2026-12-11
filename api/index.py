# Vercel entry point: exposes the FastAPI app as a Python serverless function.
import os
import sys

# Make the repo root importable so `backend` resolves on Vercel.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.main import app  # noqa: E402,F401
