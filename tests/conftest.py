import shutil
from pathlib import Path

import pytest

from robots import comun

AQUI = Path(__file__).resolve().parent.parent


@pytest.fixture
def mesa(tmp_path, monkeypatch):
    """Una copia de los datos reales con el reloj quieto. Nada de lo que pase acá toca el repo."""
    shutil.copytree(AQUI / "datos", tmp_path / "datos", ignore=shutil.ignore_patterns("*.bak"))
    monkeypatch.setattr(comun, "RAIZ", tmp_path)
    ult = comun.leer("nicho.json")["medido"]
    monkeypatch.setenv("TINO_AHORA", ult)
    for f in ("ideas.json", "planes.json", "salud.json", "semillas_extra.json", "retencion.json"):
        (tmp_path / "datos" / f).unlink(missing_ok=True)
    # premisas de mentira: las pruebas no dependen de cuáles haya cargadas hoy
    t = {"A": "Mi CRUSH", "B": "Mi abuela", "C": "Mi maestra", "D": "Gané un millón", "E": "En este pueblo", "F": "Mi maestra dijo que"}
    comun.guardar("semillas.json", [{"formato": f, "titulo": f"{t[f]} zor{f}{i}k... Y vlu{i}{f}m", "escala": "uno, dos, tres", "pista": "la llave"}
                                    for f in "ABCDEF" for i in range(15)])
    comun.guardar("usadas.json", ["Mi Maestra PROHIBIÓ Los LÁPICES... Y Aprobé Igual"])
    return tmp_path
