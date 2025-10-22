# compatibility shim used by Procfile / other hosting providers that
# expect the app to be exported from `main:app`.
from app import app  # noqa: F401
