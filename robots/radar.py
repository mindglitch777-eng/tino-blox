"""Robot 2, radar. Encuentra los videos que rompieron la barrera de su propio canal y qué tienen en común."""
import re
from collections import defaultdict

from .comun import CANAL, FORMATOS, ahora, banda, edad, formato, guardar, leer, log2, mecanismo, mediana

BORDES = (.5, 1, 2, 3, 5, 8, 14, 25, 75)


def base_canales(videos, cuando=None):
    """Mediana de vistas de cada canal con videos de 2 a 60 días. Hace falta un mínimo de 5 para confiar."""
    x = defaultdict(list)
    for v in videos.values():
        if 2 < edad(v["publicado"], cuando) < 60:
            x[v["canal"]].append(v["vistas"])
    return {c: mediana(m) for c, m in x.items() if len(m) >= 5 and mediana(m) >= 1000}


def curva(videos, base, cuando=None):
    """Qué parte de sus vistas normales suele tener un video según su edad. Permite comparar uno de ayer con uno del mes pasado."""
    g, previo = [], 0.05
    for a, b in zip((0,) + BORDES, BORDES):
        r = [v["vistas"] / base[v["canal"]] for v in videos.values() if v["canal"] in base and a <= edad(v["publicado"], cuando) < b]
        previo = min(1.0, max(previo, mediana(r, previo))) if len(r) >= 8 else previo
        g.append([b, round(previo, 3)])
    return g


def madurez(g, dias):
    a, y0 = 0.0, 0.0
    for b, y in g:
        if dias < b:
            return max(.02, y0 + (y - y0) * (dias - a) / (b - a))
        a, y0 = b, y
    return max(.02, y0)


def preparar():
    """Todos los videos del nicho, cada uno con cuántas veces rindió lo normal de su canal a la misma edad."""
    n = leer("nicho.json", {"medido": None, "canales": {}, "videos": {}})
    if not n["videos"]:
        raise RuntimeError("todavía no hay datos del nicho")
    t0 = None
    if n["medido"]:
        from .comun import fecha
        t0 = fecha(n["medido"])          # las edades se cuentan al momento de medir, no al de analizar
    V = {i: v for i, v in n["videos"].items() if v["canal"] != CANAL and (v["dura"] is None or 20 < v["dura"] <= 180)}
    base = base_canales(V, t0)
    g = curva(V, base, t0)
    filas = []
    for i, v in V.items():
        d = edad(v["publicado"], t0)
        if v["canal"] in base and d > .7:
            r = v["vistas"] / (base[v["canal"]] * madurez(g, d))
            filas.append({"id": i, "titulo": v["titulo"], "canal": n["canales"].get(v["canal"], {}).get("nombre", ""), "cid": v["canal"],
                          "base": int(base[v["canal"]]), "vistas": v["vistas"], "dias": round(d, 1), "dura": v["dura"], "veces": round(r, 1),
                          "formato": formato(v["titulo"]), "mecanismo": mecanismo(v["titulo"])})
    return n, base, g, filas


def correr():
    n, base, g, filas = preparar()
    rec = [f for f in filas if f["dias"] <= 14]
    out = sorted((f for f in rec if f["veces"] >= 3 and f["vistas"] >= 50000), key=lambda f: -f["veces"] * f["vistas"] ** .5)

    def fuerza(clave, xs):
        """Por grupo: cuánto rinde contra lo normal de cada canal (log2) y qué parte explota. Se achica si hay pocos casos."""
        gr = defaultdict(list)
        for f in xs:
            if clave(f):
                gr[clave(f)].append(f)
        sal = {}
        for k, fs in gr.items():
            por_canal = defaultdict(list)
            for f in fs:
                por_canal[f["cid"]].append(log2(max(f["veces"], .03)))
            m = [mediana(x) for x in por_canal.values()]        # un canal pesa uno, publique 3 o 60 videos
            c = len(m)
            sal[k] = {"efecto": round(sum(m) / c * c / (c + 4), 3), "explota": round(sum(f["veces"] >= 3 for f in fs) / len(fs), 3),
                      "videos": len(fs), "canales": c, "mediana": int(mediana([f["vistas"] for f in fs]))}
        return sal

    chicos = [f["vistas"] for f in filas if 2 < f["dias"] < 35 and (n["canales"].get(f["cid"], {}).get("subs") or 1e9) < 300000 and f["vistas"] >= 1024]
    piso = [1024 * 2 ** k for k in range(14)]
    nuevos = leer("nuevos.json", {"videos": {}})["videos"]
    r = {"hecho": ahora().isoformat(timespec="minutes"), "datos_de": n["medido"], "videos": len(filas), "canales": len(base), "curva": g,
         "formatos": fuerza(lambda f: f["formato"], rec), "mecanismos": fuerza(lambda f: f["mecanismo"], rec),
         "duraciones": fuerza(lambda f: banda(f["dura"]) if f["dura"] else None, filas),
         "outliers": out[:40], "reparto": [[a, sum(a <= v < a * 2 for v in chicos)] for a in piso],
         "nuevos": sorted(({"id": i, "titulo": v["titulo"], "vistas": v["vistas"], "dias": round(edad(v["publicado"]), 1),
                            "formato": formato(v["titulo"]), "mecanismo": mecanismo(v["titulo"])} for i, v in nuevos.items()),
                          key=lambda v: -v["vistas"] / max(1, v["dias"]))[:20]}
    guardar("radar.json", r)
    m = max((k for k in r["formatos"] if k != "O"), key=lambda k: r["formatos"][k]["efecto"], default="O")
    return f"{len(out)} videos explotaron en 14 días; el formato más fuerte es {FORMATOS[m].lower()}", []
