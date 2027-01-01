"""Robot 7, inspector. Revisa un guion terminado antes de gastar tiempo en animarlo.

uso: python -m robots.control guion.txt [otros_guiones.txt ...]      (sale con error si algo grave falla)
Formato: primera línea "# Título"; después "escena|voz|frase".
"""
import re
import sys
from collections import Counter
from pathlib import Path

from .comun import llano, palabras

FEAS = r"\b(roblox|minecraft|fortnite|mario|sexo|sexy|suicid\w*|droga\w*|idiota|estupid\w*|mierda|put[ao]s?)\b"


def cuenta(s):
    return len(re.findall(r"\w+", s))


def leer_guion(texto):
    titulo, lineas = "", []
    for l in texto.splitlines():
        if l.startswith("# ") and not titulo:
            titulo = l[2:].strip()
        elif l.count("|") >= 2 and l.split("|")[0].strip().isdigit():
            e, v, f = l.split("|", 2)
            lineas.append((int(e), v.strip(), f.strip()))
    return titulo, lineas


def tramas(lineas, n=4):
    k = palabras(" ".join(f for _, _, f in lineas), True)
    return {tuple(k[i:i + n]) for i in range(len(k) - n + 1)}


RITMO = 205 / 60       # palabras por segundo de nuestras voces


def tramos(lineas, seg=10):
    """Corta el guion cada 10 segundos y cuenta qué pasa en cada uno: escenas nuevas, voces y golpes (preguntas, gritos, números, diálogo)."""
    sal, pal = [], 0
    for e, v, f in lineas:
        k = int(pal / RITMO // seg)
        while len(sal) <= k:
            sal.append({"escenas": set(), "golpes": 0})
        sal[k]["escenas"].add(e)
        sal[k]["golpes"] += (v != "N") + len(re.findall(r"[¿¡]|\d|\b(?:dos|tres|cuatro|cinco|diez|cien|mil|millon)\b", llano(f))) + sum(cuenta(x) <= 3 for x in re.split(r"[.!?]+", f) if x.strip())
        pal += cuenta(f)
    return [{"desde": i * seg, "escenas": len(t["escenas"]), "golpes": t["golpes"]} for i, t in enumerate(sal)]


def revisar(texto, otros=()):
    """Devuelve (graves, avisos, medidas). Los límites salen de 13 guiones ya aprobados y de los Shorts que explotaron."""
    titulo, L = leer_guion(texto)
    if not L:
        return ["no encuentro líneas escena|voz|frase"], [], {}
    g, a = [], []
    total = sum(cuenta(f) for *_, f in L)
    esc = sorted({e for e, *_ in L})
    primera = re.split(r"(?<=[.!?])\s", L[0][2])[0]
    frases = [cuenta(x) for *_, f in L for x in re.split(r"[.!?]+", f) if x.strip()]
    dialogo = sum(v != "N" for _, v, _ in L) / len(L)
    m = {"palabras": total, "escenas": len(esc), "segundos": round(total / 205 * 60), "primera_frase": cuenta(primera),
         "dialogo": round(dialogo, 2), "voces": len({v for _, v, _ in L})}
    if not titulo:
        g.append("falta el título")
    elif len(titulo) > 100:
        g.append(f"el título tiene {len(titulo)} caracteres; el máximo es 100")
    elif not re.search(r"\b[A-ZÁÉÍÓÚÑ0-9]{2,}\b", titulo):
        a.append("el título no tiene ninguna palabra en mayúsculas")
    if not 290 <= total <= 410:
        g.append(f"{total} palabras: tiene que estar entre 290 y 410")
    if not 28 <= len(esc) <= 38:
        g.append(f"{len(esc)} escenas: tiene que estar entre 28 y 38")
    if esc != list(range(esc[0], esc[0] + len(esc))):
        g.append("hay escenas salteadas")
    if cuenta(primera) > 16:
        g.append(f"la primera frase tiene {cuenta(primera)} palabras: el problema tiene que caber en 16")
    arranque = set(palabras(" ".join(f for *_, f in L[:3])))
    if titulo and not {w[:5] for w in palabras(titulo)} & {w[:5] for w in arranque}:
        g.append("el comienzo no menciona nada de lo que promete el título")
    if max(frases) > 18:
        a.append(f"hay una frase de {max(frases)} palabras: partirla")
    if not .12 <= dialogo <= .5:
        a.append(f"diálogo {dialogo:.0%}: lo normal es entre 15 % y 45 %")
    comunes = {w for w, c in Counter(w for *_, f in L for w in set(palabras(f))).items() if c > len(L) / 4}      # muletillas: no son pista
    ini = {w for *_, f in L[:len(L) * 2 // 5] for w in palabras(f) if len(w) > 3} - comunes
    fin = {w for *_, f in L[-max(3, len(L) // 6):] for w in palabras(f) if len(w) > 3}
    if not ini & fin:
        g.append("nada del principio vuelve en el final: falta cobrar la pista")
    if "suscrib" not in llano(" ".join(f for *_, f in L[-3:])):
        a.append("no hay «suscríbete» en el cierre")
    if re.match(r"(hola|habia una vez|erase|un dia\b|me llamo|soy tino|bienvenid)", llano(L[0][2]).lstrip("¡¿ ")):
        g.append("arranca presentando: la primera frase tiene que ser el problema")
    tr = tramos(L)
    for t in tr[:-1]:                     # el último tramo suele estar incompleto
        if t["escenas"] < 2 or (t["escenas"] < 3 and not t["golpes"]):
            a.append(f"del segundo {t['desde']} al {t['desde'] + 10} pasa poco: sumar un cambio de escena o un remate")
    if tr and tr[0]["golpes"] == 0:
        a.append("en los primeros 10 segundos no hay ningún golpe: ahí es donde más gente se va")
    fin_l = " ".join(f for *_, f in L[-3:])
    cola = cuenta(re.split(r"suscrib\w*", llano(fin_l))[-1]) if "suscrib" in llano(fin_l) else 0
    if cola > 14:
        a.append(f"quedan {cola} palabras después de «suscríbete»: cortar antes")
    m["tramos"] = tr
    malas = sorted(set(re.findall(FEAS, llano(" ".join(f for *_, f in L) + " " + titulo))))
    if malas:
        g.append("palabras que no van: " + ", ".join(malas))
    if re.search(r"\bmat(ar|o|e|aron)\b|\bsangre\b|\bpistola\b", llano(" ".join(f for *_, f in L))):
        a.append("hay una palabra de violencia: confirmar que se entienda como chiste")
    mias = tramas(L)
    for nombre, o in otros:
        r = len(mias & tramas(leer_guion(o)[1])) / max(1, len(mias))
        if r > .08:
            g.append(f"repite {r:.0%} de las frases de {nombre}")
    return g, a, m


def main(args):
    if not args:
        print(__doc__)
        return 2
    otros = [(Path(p).name, Path(p).read_text(encoding="utf-8")) for p in args[1:] if Path(p).resolve() != Path(args[0]).resolve()]
    g, a, m = revisar(Path(args[0]).read_text(encoding="utf-8"), otros)
    print(" · ".join(f"{k}: {v}" for k, v in m.items() if k != "tramos"))
    for t in m.get("tramos", []):
        print(f"  {t['desde']:>3} s  {t['escenas']} escenas  {'#' * t['golpes']}")
    for x in g:
        print("FALLA ", x)
    for x in a:
        print("aviso ", x)
    print("NO PASA" if g else "PASA")
    return 1 if g else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
