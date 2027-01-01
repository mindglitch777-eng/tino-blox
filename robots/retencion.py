"""Retención real de YouTube Studio. Es el dato más valioso y no sale del RSS: se carga a mano o desde vidIQ.

uso: python -m robots.retencion datos.json
Cada fila: {"id": ..., "pct": % promedio visto, "seg": segundos promedio, "quedaron": % que se quedó a mirar (opcional), "subs": ganados (opcional)}
"""
import json
import sys
from pathlib import Path

from .comun import ahora, guardar, leer

LIMITES = {"pct": (1, 300), "seg": (1, 400), "quedaron": (1, 100), "subs": (-1000, 10 ** 7), "compartidos": (0, 10 ** 8)}


def cargar(filas):
    """Guarda solo números posibles y de videos nuestros. Devuelve cuántos entraron y por qué no los demás."""
    r, propios = leer("retencion.json", {"medido": None, "videos": {}}), leer("canal.json", {"videos": {}})["videos"]
    n, fuera = 0, []
    for f in filas if isinstance(filas, list) else []:
        i = f.get("id") if isinstance(f, dict) else None
        if i not in propios:
            fuera.append(f"{i}: no es un video del canal")
            continue
        v = {k: round(float(f[k]), 1) for k, (a, b) in LIMITES.items() if isinstance(f.get(k), (int, float)) and a <= f[k] <= b}
        if "pct" not in v:
            fuera.append(f"{i}: falta un porcentaje creíble")
            continue
        r["videos"][i] = {**r["videos"].get(i, {}), **v, "medido": ahora().isoformat(timespec="minutes")}
        n += 1
    if n:
        r["medido"] = ahora().isoformat(timespec="minutes")
        guardar("retencion.json", r)
    return n, fuera


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    n, fuera = cargar(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    print(n, "videos con retención cargada", *fuera, sep="\n")
