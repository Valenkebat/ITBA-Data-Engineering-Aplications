"""Fixtures compartidas: respuestas de ejemplo y una sesión HTTP falsa."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def cargar_json(nombre: str) -> Any:
    """Lee un JSON de la carpeta fixtures."""
    return json.loads((FIXTURES / nombre).read_text(encoding="utf-8"))


class RespuestaFalsa:
    """Imita lo mínimo de `requests.Response` que usan los extractores."""

    def __init__(self, status_code: int, cuerpo: Any = None) -> None:
        self.status_code = status_code
        self._cuerpo = cuerpo

    @property
    def ok(self) -> bool:
        return self.status_code < 400

    def json(self) -> Any:
        return self._cuerpo

    def raise_for_status(self) -> None:
        if not self.ok:
            raise RuntimeError(f"HTTP {self.status_code}")


class SesionFalsa:
    """Sesión que responde según la URL y guarda cada pedido para inspeccionarlo."""

    def __init__(self, respuestas: dict[str, RespuestaFalsa]) -> None:
        self.respuestas = respuestas
        self.pedidos: list[tuple[str, dict[str, Any]]] = []

    def get(self, url: str, params: dict[str, Any] | None = None, timeout: int | None = None) -> RespuestaFalsa:
        self.pedidos.append((url, params or {}))
        return self.respuestas.get(url, RespuestaFalsa(404))


@pytest.fixture
def sesion_falsa() -> type[SesionFalsa]:
    """Clase de sesión falsa para construir en cada test."""
    return SesionFalsa
