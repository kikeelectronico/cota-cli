EXIT_ERROR = 1       # error genérico / respuesta de error de la API
EXIT_USAGE = 2       # uso incorrecto o datos inválidos
EXIT_AUTH = 3        # sin sesión, sesión caducada, 401/403
EXIT_NOT_FOUND = 4   # 404
EXIT_INTEGRITY = 5   # checksum SHA-256 no coincide
EXIT_NETWORK = 6     # no se pudo contactar con la API


class CotaError(Exception):
    def __init__(self, message: str, code: int = EXIT_ERROR):
        super().__init__(message)
        self.message = message
        self.code = code
