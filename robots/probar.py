"""Corre las pruebas de falla y anota el resultado para la página. No frena a los robots: solo avisa."""
import os
import re
import subprocess
import sys

from .comun import RAIZ, ahora, edad, guardar, leer

previo = leer("pruebas.json")
if os.environ.get("EVENTO") == "schedule" and previo and previo["fallaron"] == 0 and edad(previo["hecho"]) < .9:
    sys.exit(print("ya se probaron hoy"))
limpio = {k: v for k, v in os.environ.items() if k not in ("YT_API_KEY", "EVENTO")}
r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-n", "auto"], cwd=RAIZ, capture_output=True, text=True, env=limpio)
print(r.stdout[-6000:], r.stderr[-1500:])
n = {k: int(v) for v, k in re.findall(r"(\d+) (passed|failed|error)", r.stdout)}
guardar("pruebas.json", {"hecho": ahora().isoformat(timespec="minutes"), "pasaron": n.get("passed", 0),
                         "fallaron": n.get("failed", 0) + n.get("error", 0) + (0 if n else 1)})
