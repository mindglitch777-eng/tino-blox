"""Enciende los robots en orden. Si uno falla, los demás siguen con el último dato bueno y queda anotado en salud.json."""
import os
import sys

from . import aprender, guion, ideas, medir, olas, panel, radar, vigia
from .comun import ahora, edad, guardar, leer

ROBOTS = (("medidor", medir.propio), ("nicho", medir.nicho), ("explorador", medir.explorar), ("radar", radar.correr), ("olero", olas.correr),
          ("aprendiz", aprender.correr), ("ideólogo", ideas.correr), ("guionista", guion.correr), ("vigía", vigia.correr))


def uno(nombre, tarea, salud):
    d = salud["robots"].setdefault(nombre, {"seguidas": 0, "ultimo_ok": None})
    d["intento"] = ahora().isoformat(timespec="minutes")
    try:
        d["resumen"], notas = tarea()
        d.update(bien=True, error=None, seguidas=0, ultimo_ok=d["intento"], notas=notas)
    except Exception as e:                       # a propósito: ninguna falla puede frenar a los demás
        d.update(bien=False, error=f"{type(e).__name__}: {e}"[:300], seguidas=d["seguidas"] + 1)
    print(("bien  " if d["bien"] else "FALLA "), nombre, "·", d["resumen"] if d["bien"] else d["error"], *d.get("notas", []) if d["bien"] else "")
    return d["bien"]


def toca(horas=2.5):
    """Las citas de GitHub llegan tarde o no llegan: se piden de más y se trabaja solo cuando hace falta."""
    d = leer("salud.json", {"robots": {}})["robots"].get("medidor", {})
    if os.environ.get("EVENTO") != "schedule" or not d.get("intento"):
        return True
    return edad(d["intento"]) * 24 >= (horas if d.get("bien") else .4)      # si la última medición falló, no se espera


def main(robots=ROBOTS):
    if not toca():
        print("todavía no toca")
        return 0
    salud = leer("salud.json", {"robots": {}})
    for nombre, tarea in robots:
        uno(nombre, tarea, salud)
        guardar("salud.json", salud)
    uno("cartelero", panel.correr, salud)
    guardar("salud.json", salud)
    # Solo se pinta de rojo (y GitHub manda un mail) cuando algo lleva tres corridas sin andar.
    return 1 if any(d["seguidas"] >= 3 for d in salud["robots"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
