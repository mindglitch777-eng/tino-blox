"""Robot 1, medidor. Guarda cómo crece nuestro canal (cada corrida) y cómo va el nicho (una vez por día)."""
import datetime as dt
import os
import re

from .comun import CANAL, ahora, edad, fecha, guardar, leer
from .fuentes import SinDatos, primera

CONSULTAS = ["mi maestra roblox historia", "mi mamá roblox historia animada", "historia roblox animada", "mi papá roblox historia narrada",
             "un millón reto roblox historia", "mi crush roblox historia", "mi mejor amigo roblox historia", "en este pueblo roblox historia"]


def propio(fuentes=None):
    c = leer("canal.json", {"canal": [], "videos": {}})
    (canales, videos), fuente, motivos = primera(lambda f: f.traer([CANAL]), fuentes)
    videos = {i: v for i, v in videos.items() if v["canal"] == CANAL}
    if not videos:
        raise SinDatos("la respuesta no trae ningún video de Tino Blox")
    t = ahora().isoformat(timespec="minutes")
    d = canales.get(CANAL) or {}
    if d.get("subs") is not None:
        if not c["canal"] or fecha(t) > fecha(c["canal"][-1][0]):
            c["canal"].append([t, d["subs"], d["vistas"], d["videos"]])
    for i, v in videos.items():
        x = c["videos"].setdefault(i, {"publicado": v["publicado"], "dura": None, "medidas": []})
        x["titulo"] = v["titulo"]
        x["dura"] = v["dura"] or x["dura"]
        m = x["medidas"]
        if not m or fecha(t) > fecha(m[-1][0]):
            m.append([t, v["vistas"], v["likes"], v["comentarios"]])
        x["medidas"] = podar(m, v["publicado"])
    guardar("canal.json", c)
    return f"{len(videos)} videos del canal por {fuente}", motivos


def podar(m, publicado):
    """Todas las medidas de los primeros 4 días; después, una por día. Así el archivo no crece sin fin."""
    sal, dia = [], None
    for x in m[:-1]:
        d = fecha(x[0]).date()
        if edad(publicado, fecha(x[0])) <= 4 or d != dia:
            sal.append(x)
        dia = d
    return sal + m[-1:]


def nicho(fuentes=None, horas=float(os.environ.get("NICHO_HORAS", 20))):
    n = leer("nicho.json", {"medido": None, "canales": {}, "videos": {}})
    lista = [c for c in leer("canales.json", []) if c != CANAL]
    nuevos = sum(c not in n["canales"] for c in lista) > len(lista) * .1        # si se sumaron canales, no se espera a mañana
    if n["medido"] and edad(n["medido"]) * 24 < (2 if nuevos else horas):
        return "el nicho ya se midió hoy", []
    (canales, videos), fuente, motivos = primera(lambda f: f.traer(lista, 2 if f.nombre.startswith("API") else 1), fuentes)
    if len(canales) < len(lista) * .3:
        raise SinDatos(f"solo respondieron {len(canales)} de {len(lista)} canales: se conservan los datos anteriores")
    for i, v in videos.items():
        v["dura"] = v["dura"] or n["videos"].get(i, {}).get("dura")
    n["canales"].update({i: {k: x if x is not None else n["canales"].get(i, {}).get(k) for k, x in c.items()} for i, c in canales.items()})
    n["videos"].update(videos)
    n["videos"] = {i: v for i, v in n["videos"].items() if edad(v["publicado"]) < 75}
    n["medido"] = ahora().isoformat(timespec="minutes")
    guardar("nicho.json", n)
    return f"{len(videos)} videos de {len(canales)} canales por {fuente}", motivos


def explorar(fuentes=None, dias=10, horas=20):
    """Busca lo nuevo fuera de los canales conocidos y suma a la lista los que explotan en español."""
    if fuentes is None and not os.environ.get("YT_API_KEY"):
        return "en pausa: para buscar canales nuevos necesita la clave de YouTube", []
    e = leer("nuevos.json", {"medido": None, "videos": {}, "sumados": []})
    if e["medido"] and edad(e["medido"]) * 24 < horas:
        return "la búsqueda ya se hizo hoy", []
    desde = (ahora() - dt.timedelta(days=dias)).strftime("%Y-%m-%dT00:00:00Z")
    lista = leer("canales.json", [])
    v, fuente, motivos = primera(lambda f: f.buscar(CONSULTAS, desde), fuentes)
    es = {i: x for i, x in v.items() if x["idioma"] == "es" or re.search(r"[áéíóúñ¿¡]| mi | el | que | la ", f" {x['titulo'].lower()} ")}
    e["videos"] = {i: x for i, x in es.items() if x["canal"] not in lista and x["vistas"] >= 100000 and (x["dura"] or 0) > 45}
    fuerza = {}
    for x in e["videos"].values():
        if x["vistas"] >= 700000 and re.search("roblox|blox", (x["titulo"] + " ").lower()) or x["vistas"] >= 3000000:
            fuerza[x["canal"]] = max(fuerza.get(x["canal"], 0), x["vistas"])
    nuevos = sorted(fuerza, key=lambda c: -fuerza[c])[:3]
    if nuevos and len(lista) < 90:
        guardar("canales.json", lista + nuevos)
        e["sumados"] = (e["sumados"] + [[ahora().date().isoformat(), c] for c in nuevos])[-60:]
    e["medido"] = ahora().isoformat(timespec="minutes")
    guardar("nuevos.json", e)
    return f"{len(e['videos'])} videos nuevos fuertes; {len(nuevos)} canales sumados a la vigilancia", motivos


def totales(subs, vistas, videos):
    """Carga a mano los totales del canal (salen gratis de vidIQ) cuando no hay clave de YouTube."""
    c = leer("canal.json", {"canal": [], "videos": {}})
    subs, vistas, videos = int(subs), int(vistas), int(videos)
    ult = c["canal"][-1] if c["canal"] else None
    if min(subs, vistas, videos) < 0 or ult and ult[2] and not ult[2] * .5 <= vistas <= ult[2] * 50 + 10 ** 6:
        raise ValueError("los totales no son creíbles: no se guardan")
    c["canal"].append([ahora().isoformat(timespec="minutes"), subs, vistas, videos])
    guardar("canal.json", c)


if __name__ == "__main__":
    import sys
    totales(*sys.argv[1:4])
