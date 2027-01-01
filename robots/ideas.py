"""Robot 5, ideólogo. Puntúa las premisas disponibles, descarta las repetidas y arma la próxima tanda de 21 videos."""
import datetime as dt
import gzip
import json
import math
import random
from collections import Counter

from .aprender import predecir, sortear
from .comun import AR, FORMATOS, ahora, guardar, ingredientes, leer, mecanismo, palabras, parecido, ruta
from .olas import ventaja


def pesos_de_palabras(titulos):
    n = Counter(w for t in titulos for w in set(palabras(t)))
    N = max(1, len(titulos))
    d = {w: math.log((N + 1) / (c + .5)) for w, c in n.items()}
    d["*"] = math.log((N + 1) / .5)
    return d


def titulos_ajenos():
    t = [(v["titulo"], v["vistas"]) for v in leer("nicho.json", {"videos": {}})["videos"].values()]
    t += [(v["titulo"], v["vistas"]) for v in leer("nuevos.json", {"videos": {}})["videos"].values()]
    try:
        with gzip.open(ruta("base.json.gz"), "rt", encoding="utf-8") as a:
            t += [(x[2], x[5]) for x in json.load(a)]
    except (OSError, ValueError):
        pass
    return list(dict(t).items())


def el_mas_parecido(titulo, otros, idf):
    """(parecido, título) del que más se le parece. Solo compara los que comparten al menos una palabra."""
    k = set(palabras(titulo))
    return max(((parecido(titulo, o, idf), o) for o in otros if k & set(palabras(o))), default=(0.0, ""))


def evaluar():
    cfg = leer("config.json", {})
    a, r, modelo, ol = leer("aprendizaje.json", {}), leer("radar.json", {}), leer("modelo.json"), leer("olas.json", {})
    propias = leer("usadas.json", []) + [v["titulo"] for v in leer("canal.json", {"videos": {}})["videos"].values()]
    ajenos = [t for t, _ in titulos_ajenos()]
    idf = pesos_de_palabras(ajenos + propias)
    tope = cfg.get("umbral_parecido", .42)
    sal = []
    for s in leer("semillas.json", []) + leer("semillas_extra.json", []):
        if s["formato"] not in cfg.get("formatos_en_uso", "ABCDE") or len(s["titulo"]) > 100:
            continue
        pn, tn = el_mas_parecido(s["titulo"], propias, idf)
        pa, ta = el_mas_parecido(s["titulo"], ajenos, idf)
        m = mecanismo(s["titulo"])
        f = a.get("formatos", {}).get(s["formato"], {}).get("efecto", 0)
        calor = r.get("mecanismos", {}).get(m, {}).get("efecto", 0) if m != "otro" else 0
        modelo_p = predecir(modelo, s["titulo"], 105) if modelo else 0
        ola = ventaja(s["titulo"], ol)
        puntos = f + .5 * calor + ola + a.get("confianza", 0) * modelo_p - 1.2 * max(pn, pa)
        motivo = None
        if pn >= tope:
            motivo = f"muy parecida a una nuestra: {tn}"
        elif pa >= tope:
            motivo = f"ya existe en otro canal: {ta}"
        porque = [f"{FORMATOS[s['formato']].lower()} rinde {2 ** f:.1f} veces lo normal".replace(".", ",")]
        fuertes = [x for x in ol.get("olas", []) if x["claves"][0] in ingredientes(s["titulo"]) and x["ventaja"] > .25]
        if fuertes:
            x = fuertes[0]
            porque.append(f"{x['nombre'].lower()} explotó en {x['chicos']['explotaron']} de {x['chicos']['videos']} videos de canales chicos")
        porque.append("nadie lo hizo parecido" if max(pn, pa) < .2 else "hay algo parecido, pero con otra vuelta")
        sal.append({**s, "porque": porque, "mecanismo": m, "puntos": round(puntos, 3), "novedad": round(1 - max(pn, pa), 2), "descartada": motivo})
    return sorted(sal, key=lambda x: (x["descartada"] is not None, -x["puntos"]))


def repartir(formatos, n, piso, semilla, maximo=99):
    """Cuántos videos lleva cada formato: un piso para seguir probando y el resto por sorteo según lo aprendido."""
    fs = list(formatos)
    piso = min(piso, n // len(fs))
    cupo = {f: piso for f in fs}
    tope = max(-(-n // len(fs)), min(maximo, (n + 1) // 2 - 1))      # nunca más de la mitad: no pueden salir dos seguidos iguales
    for i in range(n - piso * len(fs)):
        s = sortear(formatos, f"{semilla}-{i}")
        libre = [f for f in fs if cupo[f] < tope]
        cupo[max(libre, key=lambda f: s[f])] += 1
    return cupo


def ordenar(cupo, semilla):
    """Intercala los formatos sin repetir dos seguidos."""
    rnd, resto, sal = random.Random(semilla), dict(cupo), []
    while any(resto.values()):
        op = [f for f in resto if resto[f] and (not sal or f != sal[-1])]
        if not op:
            break
        urgente = [f for f in op if resto[f] * 2 > sum(resto.values())]
        f = urgente[0] if urgente else rnd.choices(op, [resto[x] ** 2 for x in op])[0]
        sal.append(f)
        resto[f] -= 1
    return sal


def encargos(libres, n=4):
    """Lo que Claude tiene que inventar: mezclas que funcionan en canales chicos y de las que nos quedan menos de 3 premisas."""
    o = leer("olas.json", {})
    sal = []
    for x in sorted(o.get("olas", []) + o.get("mezclas", []), key=lambda x: -x["ventaja"]):
        hay = sum(set(x["claves"]) <= set(ingredientes(e["titulo"])) for e in libres)
        repetido = any(set(x["claves"]) & set(y["claves"]) for y in sal)
        if x["ventaja"] > .25 and x["chicos"]["videos"] >= 5 and hay < 3 and not repetido:
            sal.append({"claves": x["claves"], "nombre": x["nombre"], "tenemos": hay, "chicos": x["chicos"], "ejemplos": x["ejemplos"]})
    return sal[:n]


def semana_siguiente(t, primera="2027-01-10"):
    """El domingo de la semana a planear. El viernes a las 9:00 queda cerrada la que viene y se pasa a la otra."""
    dom = t.date() + dt.timedelta(days=(6 - t.weekday()) % 7 or 7)
    if t.weekday() == 5 or (t.weekday() == 4 and t.hour >= 9):
        dom += dt.timedelta(days=7)
    return max(dom, dt.date.fromisoformat(primera))


def correr():
    cfg, a = leer("config.json", {}), leer("aprendizaje.json", {})
    t = ahora().astimezone(AR)
    dom = semana_siguiente(t, cfg.get("primera_semana", "2027-01-10"))
    previo = leer("ideas.json", {"semana": None, "plan": []})
    if previo["plan"] and previo["semana"] == dom.isoformat() and t.weekday() == 4 and t.hour < 9:
        return f"viernes: el plan de la semana del {dom.day}/{dom.month} queda fijo para producirlo", []
    if previo["plan"] and previo["semana"] and previo["semana"] < dom.isoformat():     # la semana cerrada pasa a usadas
        usadas = leer("usadas.json", [])
        guardar("usadas.json", list(dict.fromkeys(usadas + [p["titulo"] for p in previo["plan"]])))
        guardar("planes.json", {**leer("planes.json", {}), previo["semana"]: [[p["sale"], p["formato"], p["titulo"]] for p in previo["plan"]]})
    ev = evaluar()
    libres = [e for e in ev if not e["descartada"]]
    # Un formato sin premisas no puede pedir lugar
    con = [f for f in cfg["formatos_en_uso"] if any(e["formato"] == f for e in libres)]
    fs = {f: a.get("formatos", {}).get(f, {"efecto": 0.0, "duda": .8}) for f in (con if len(con) > 1 else cfg["formatos_en_uso"])}
    horas = cfg["horarios"]
    cupo = repartir(fs, 7 * len(horas), cfg["piso_por_formato"], dom.isoformat(), cfg.get("tope_por_formato", 99))
    cola = {f: [e for e in libres if e["formato"] == f] for f in fs}
    plan, meca = [], []
    for i, f in enumerate(ordenar(cupo, dom.isoformat())):
        op = cola[f] or max(cola.values(), key=len)
        if not op:
            break
        e = next((x for x in op if x["mecanismo"] == "otro" or x["mecanismo"] not in meca[-2:]), op[0])
        op.remove(e)
        meca.append(e["mecanismo"])
        plan.append({"sale": f"{dom + dt.timedelta(days=i // len(horas))} {horas[i % len(horas)]}", **{k: e[k] for k in
                    ("formato", "titulo", "escala", "pista", "mecanismo", "puntos", "novedad", "porque")}})
    guardar("ideas.json", {"hecho": ahora().isoformat(timespec="minutes"), "libres": len(libres),
                           "stock": {f: sum(e["formato"] == f for e in libres) for f in fs},
                           "descartadas": [{"titulo": e["titulo"], "motivo": e["descartada"]} for e in ev if e["descartada"]],
                           "encargos": encargos(libres), "cupo": cupo, "banco": [{k: e[k] for k in ("formato", "titulo", "puntos")} for e in libres if e["titulo"] not in {p["titulo"] for p in plan}], "semana": dom.isoformat(), "plan": plan})
    return (f"{len(libres)} premisas listas; semana del {dom.day}/{dom.month} con "
            + ", ".join(f"{n} de {FORMATOS[f].lower()}" for f, n in cupo.items())), []
