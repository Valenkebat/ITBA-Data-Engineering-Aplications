"""Tests de los nombres de schema que se insertan en el SQL."""

from __future__ import annotations

import pytest

from radar_financiero.config import entre_comillas


def test_schema_que_empieza_con_numero_va_entre_comillas() -> None:
    assert entre_comillas("2026_valentin_kebat_schema") == '"2026_valentin_kebat_schema"'


@pytest.mark.parametrize("nombre", ['mi"schema', "schema; DROP TABLE x", "con espacio", ""])
def test_nombres_que_podrian_inyectar_sql_se_rechazan(nombre: str) -> None:
    with pytest.raises(ValueError):
        entre_comillas(nombre)
