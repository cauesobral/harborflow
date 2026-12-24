"""Grava o contrato da API, de onde saem os tipos do front-end.

uv run python -m scripts.exportar_openapi ../frontend/openapi.json
"""

import json
import sys
from pathlib import Path

from app.main import app


def main() -> None:
    texto = json.dumps(app.openapi(), ensure_ascii=False, indent=2)
    Path(sys.argv[1]).write_text(texto + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
