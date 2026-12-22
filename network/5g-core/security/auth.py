"""Control de acceso de la API: token Bearer, cerrado por defecto."""
import hmac

PUBLIC_PATHS = {"/api/health"}
MIN_TOKEN_LENGTH = 32


def check_access(path: str, authorization: str, token: str) -> int:
    """Devuelve 200 (permitido), 401 (sin credencial válida) o 503 (sin configurar)."""
    if path in PUBLIC_PATHS or not (path == "/api" or path.startswith("/api/")):
        return 200
    if len(token) < MIN_TOKEN_LENGTH:
        return 503
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer":
        return 401
    if not hmac.compare_digest(value.encode(), token.encode()):
        return 401
    return 200
