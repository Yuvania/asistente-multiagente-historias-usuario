"""Smoke test para comprobar el fixture ficticio en una imagen Docker construida."""
from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "ejemplos" / "matricula_demo"
REQUIRED_FILES = (
    "README.md",
    "mapa_dependencias.md",
    "web/src/models/regla.ts",
    "web/src/models/modelo.ts",
    "web/src/data/dato.ts",
    "web/src/services/notaService.ts",
    "web/src/services/matriculaService.ts",
    "web/src/services/estudianteService.ts",
    "web/src/services/expedienteService.ts",
    "web/src/services/catalogoService.ts",
    "web/src/pages/NotaPage.tsx",
    "web/src/pages/MatriculaPage.tsx",
)


def main() -> None:
    if not FIXTURE.is_dir():
        raise SystemExit("Falta el directorio de fixtures ficticios en la imagen.")
    for relative in REQUIRED_FILES:
        path = FIXTURE / relative
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            raise SystemExit(f"El archivo del fixture no se puede leer: {relative}") from None
        if not content.strip():
            raise SystemExit(f"El archivo del fixture está vacío: {relative}")
    print(f"docker_fixture_smoke=passed files={len(REQUIRED_FILES)} root={FIXTURE}")


if __name__ == "__main__":
    main()
