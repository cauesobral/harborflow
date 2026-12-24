import pytest
from pydantic import ValidationError

from app.config import Config


def test_exige_a_uri_do_banco(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MONGODB_URI")

    with pytest.raises(ValidationError, match="MONGODB_URI"):
        Config(_env_file=None)


def test_nao_expoe_a_uri_ao_imprimir(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MONGODB_URI", "mongodb://usuario:s3nh4-do-banco@servidor")

    assert "s3nh4-do-banco" not in repr(Config(_env_file=None))


def test_recusa_segredo_curto(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SEGREDO", "curto")

    with pytest.raises(ValidationError, match="JWT_SEGREDO"):
        Config(_env_file=None)
