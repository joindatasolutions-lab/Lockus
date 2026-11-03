"""Errores de dominio con codigos publicos estables y sin datos de entrada."""


class WialonParseError(ValueError):
    """Fixed diagnostics without input values, safe for queue storage."""


class Problem(Exception):
    def __init__(self, status: int, code: str, headers: dict[str, str] | None = None) -> None:
        self.status = status
        self.code = code
        self.headers = headers
        super().__init__(code)
