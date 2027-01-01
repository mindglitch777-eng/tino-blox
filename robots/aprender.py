"""Robot 3, aprendiz. Compara cada video nuestro con lo esperable, corrige las apuestas y controla sus propias predicciones."""
import gzip
import json
import math
import random
import re
from collections import Counter, defaultdict

from .comun import AR, FORMATOS, INGREDIENTES, ahora, banda, edad, etapa, fecha, formato, guardar, ingredientes, leer, log2, mecanismo, mediana, palabras, ruta
from .radar import madurez

PESO_NICHO = 4        # el nicho vale como 4 videos nuestros: manda al principio y se diluye con resultados propios
RUIDO = 1.6           # cuánto varía, en log2, un Short contra otro del mismo formato (medido en el nicho)


def impulso(m):
    """Vistas que sumó en las últimas 24 horas medidas, o None si todavía no hay 16 horas de mediciones."""
    t1, v1 = fecha(m[-1][0]), m[-1][1]
    previos = [(h, x[1]) for x in m[:-1] if (h := (t1 - fecha(x[0])).total_seconds() / 3600) >= 16]
    if not previos:
        return None
    h, v0 = min(previos, key=lambda p: abs(p[0] - 24))
    return max(0, v1 - v0) * 24 / h


def proyeccion(vistas, dias, g, imp):
    """Dónde va a terminar un video. YouTube empuja por tandas: si ya se frenó, no se le regalan vistas que no van a venir."""
    techo = vistas / madurez(g, dias)
    return techo if imp is None else min(techo, vistas + 2.5 * imp)


def momento(vistas, dias, imp):
    if imp is None:
        return "midiendo"
    return "creciendo" if imp >= max(60, vistas * .05) else "frenado"


def sumar_retencion(filas):
    """Si hay retención cargada, un video que se mira más que los otros sube hasta medio punto, aunque YouTube lo haya mostrado poco."""
    r = leer("retencion.json", {"videos": {}})["videos"]
    pct = [r[f["id"]]["pct"] for f in filas if "pct" in r.get(f["id"], {})]
    med = mediana(pct) if len(pct) >= 4 else None
    for f in filas:
        f["retencion"] = r.get(f["id"], {}).get("pct")
        if med and f["retencion"]:
            f["y"] += max(-.5, min(.5, (f["retencion"] - med) / 20))
    return med


def resultados():
    """Una fila por video nuestro: cuántas veces más (o menos) rindió que lo normal del canal a la misma edad."""
    c, r = leer("canal.json", {"canal": [], "videos": {}}), leer("radar.json", {})
    g = r.get("curva") or [[75, 1.0]]
    filas = []
    for i, v in c["videos"].items():
        m = [x for x in v["medidas"] if x[1] is not None]
        if not m:
            continue
        t, vistas = m[-1][0], m[-1][1]
        d = edad(v["publicado"], fecha(t))
        if d < .7:                       # recién publicado: todavía no dice nada
            continue
        h = fecha(v["publicado"]).astimezone(AR).hour
        imp = impulso(m)
        filas.append({"id": i, "titulo": v["titulo"], "publicado": v["publicado"], "vistas": vistas, "likes": m[-1][2], "dias": round(d, 1),
                      "maduras": proyeccion(vistas, d, g, imp), "impulso": None if imp is None else round(imp), "momento": momento(vistas, d, imp), "etapa": etapa(vistas, momento(vistas, d, imp)), "ingredientes": ingredientes(v["titulo"]), "formato": formato(v["titulo"]), "mecanismo": mecanismo(v["titulo"]),
                      "banda": banda(v["dura"]), "hora": "12:00" if 10 <= h < 15 else "17:00" if 15 <= h < 19 else "21:00"})
    normal = mediana([f["maduras"] for f in filas], 1) or 1
    for f in filas:
        f["veces"] = round(f["maduras"] / normal, 2)
        f["y"] = max(-4.0, min(4.0, log2(f["maduras"] / normal))) if f["maduras"] else -4.0
        f["maduras"] = int(f["maduras"])
    sumar_retencion(filas)
    return filas, normal


def creencia(ys, previo, peso=PESO_NICHO):
    """Media y duda de una opción, mezclando lo que dice el nicho con lo que nos pasó a nosotros."""
    n = len(ys)
    return {"efecto": round((previo * peso + sum(ys)) / (peso + n), 3), "duda": round(RUIDO / math.sqrt(peso + n), 3), "propios": n}


def tabla(filas, clave, previos, opciones):
    gr = defaultdict(list)
    for f in filas:
        gr[f[clave]].append(f["y"])
    return {o: creencia(gr[o], previos.get(o, {}).get("efecto", 0.0)) for o in opciones}


# ---------- predictor de títulos: regresión con penalización, probada siempre con videos que no vio ----------

def rasgos(titulo, dura):
    t = re.sub(r"#\w+", "", titulo).strip()
    k = palabras(t, True)
    f = {"p:" + w for w in k} | {f"p:{a} {b}" for a, b in zip(k, k[1:])}
    f |= {f"largo{min(4, len(t) // 20)}", "f:" + formato(titulo), "m:" + mecanismo(titulo)}
    may = sum(w.isupper() and len(w) > 2 for w in re.findall(r"\w+", t))
    f.add(f"mayusculas{min(3, may)}")
    f |= {n for n, r in (("puntos", r"\.\.\.|…"), ("pregunta", r"[¿?]"), ("numero", r"\d")) if re.search(r, t)}
    if dura:
        f.add("d:" + str(banda(dura)))
    return f


def ejemplos():
    n = leer("nicho.json", {"medido": None, "videos": {}})
    V = {}
    try:
        with gzip.open(ruta("base.json.gz"), "rt", encoding="utf-8") as a:
            V = {x[0]: {"canal": x[1], "titulo": x[2], "publicado": x[3], "dura": x[4], "vistas": x[5]} for x in json.load(a)}
    except (OSError, ValueError):
        pass
    t0 = fecha(n["medido"]) if n["medido"] else ahora()
    V.update({i: v for i, v in n["videos"].items() if edad(v["publicado"], t0) > 2.5 and (v["dura"] is None or 20 < v["dura"] <= 180)})
    por = defaultdict(list)
    for i, v in V.items():
        por[v["canal"]].append((v["publicado"], i, v))
    sal = []
    for c, xs in por.items():
        xs.sort(key=lambda x: x[0])
        if len(xs) < 12:
            continue
        for k, (_, i, v) in enumerate(xs):
            m = mediana([u["vistas"] for _, j, u in xs[max(0, k - 15):k + 16] if j != i])
            if m >= 500:
                sal.append((v["publicado"], v["titulo"], v["dura"], max(-5, min(5, log2((v["vistas"] + 1) / m)))))
    return sorted(sal, key=lambda x: x[0])


def entrenar(ej, lam=300):
    import numpy as np
    F = [rasgos(t, d) for _, t, d, _ in ej]
    cn = Counter(a for f in F for a in f)
    voc = {a: i for i, a in enumerate(a for a, c in sorted(cn.items()) if c >= 12)}
    X = np.zeros((len(F), len(voc)))
    for i, f in enumerate(F):
        X[i, [voc[a] for a in f if a in voc]] = 1
    y = np.array([e[3] for e in ej], float)
    m = X.mean(0)
    w = np.linalg.solve((X - m).T @ (X - m) + lam * np.eye(len(voc)), (X - m).T @ (y - y.mean()))
    return {"b": float(-(m @ w)), "w": {a: round(float(w[i]), 4) for a, i in voc.items() if abs(w[i]) > .004}}


def predecir(modelo, titulo, dura=None):
    return modelo["b"] + sum(modelo["w"].get(a, 0) for a in rasgos(titulo, dura)) if modelo else 0.0


def rangos(xs):
    o = sorted(range(len(xs)), key=lambda i: xs[i])
    r, i = [0.0] * len(xs), 0
    while i < len(o):                    # los empates comparten el rango medio
        j = i
        while j + 1 < len(o) and xs[o[j + 1]] == xs[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2
        i = j + 1
    return r


def acierto(p, y):
    """Correlación de rangos: 1 es orden perfecto, 0 es azar."""
    if len(p) < 3 or len(set(p)) < 2 or len(set(y)) < 2:
        return 0.0
    a, b = rangos(p), rangos(y)
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((x - mb) ** 2 for x in b))
    return sum((x - ma) * (z - mb) for x, z in zip(a, b)) / den


def examen(ej):
    """Entrena con lo viejo y se toma examen con lo más nuevo (20 %). De acá sale cuánta confianza merece."""
    corte = int(len(ej) * .8)
    if corte < 300:
        return None
    m = entrenar(ej[:corte])
    p, y = [predecir(m, t, d) for _, t, d, _ in ej[corte:]], [e[3] for e in ej[corte:]]
    k = max(1, len(p) // 10)
    top = sorted(range(len(p)), key=lambda i: -p[i])[:k]
    return {"acierto": round(acierto(p, y), 3), "explotan_elegidos": round(sum(y[i] >= log2(3) for i in top) / k, 3),
            "explotan_al_azar": round(sum(v >= log2(3) for v in y) / len(y), 3), "probados": len(y), "entrenados": corte}


def sortear(tab, semilla):
    """Muestreo de Thompson: sortea según lo que cree y lo que duda. Prueba más lo prometedor sin dejar de explorar."""
    rnd = random.Random(semilla)
    return {o: rnd.gauss(c["efecto"], c["duda"]) for o, c in tab.items()}


def correr():
    r = leer("radar.json", {})
    filas, normal = resultados()
    a = leer("aprendizaje.json", {})
    formatos = tabla(filas, "formato", r.get("formatos", {}), [k for k in FORMATOS if k != "O"])
    duras = tabla([f for f in filas if f["banda"]], "banda", r.get("duraciones", {}), ["60 a 90 s", "90 a 110 s", "110 a 125 s"])
    horas = tabla(filas, "hora", {}, ["12:00", "17:00", "21:00"])
    hoy = ahora().date().isoformat()
    modelo = leer("modelo.json")
    ex = a.get("examen")
    if modelo is None or a.get("modelo_de", "") != hoy:
        ej = ejemplos()
        ex = examen(ej)
        if ex:
            modelo = entrenar(ej)
            guardar("modelo.json", modelo)
    # Control de sí mismo: ¿lo que predijo antes de publicar se cumplió?
    pred = a.get("predicciones", {})
    pares = [(pred[f["id"]], f["y"]) for f in filas if f["id"] in pred and f["dias"] >= 2]
    propio = round(acierto([p for p, _ in pares], [y for _, y in pares]), 3) if len(pares) >= 8 else None
    confianza = max(0.0, min(1.0, 3 * (ex or {}).get("acierto", 0)))
    if propio is not None:
        n = len(pares)
        confianza = max(0.0, min(1.0, (confianza * 20 + max(0, propio) * n) / (20 + n)))
    for i, v in leer("canal.json", {"videos": {}})["videos"].items():
        if i not in pred and edad(v["publicado"]) < .7 and modelo:      # se anota antes de saber el resultado
            fo = formatos.get(formato(v["titulo"]), {}).get("efecto", 0)
            pred[i] = round(fo + confianza * predecir(modelo, v["titulo"], v["dura"]), 3)
    lecciones = redactar(filas, formatos, ex)
    guardar("aprendizaje.json", {
        "hecho": ahora().isoformat(timespec="minutes"), "modelo_de": hoy if modelo else "", "normal": int(normal), "formatos": formatos,
        "duraciones": duras, "horas": horas, "examen": ex, "acierto_propio": propio, "confianza": round(confianza, 3),
        "diagnostico": diagnostico(filas), "predicciones": pred, "videos": sorted(filas, key=lambda f: f["publicado"]), "lecciones": lecciones})
    return f"aprendió de {len(filas)} videos nuestros; confianza en su predictor de títulos: {confianza:.0%}", []


def plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def diagnostico(filas):
    """Por qué rinden distinto nuestros videos, separando lo medido de lo que falta medir."""
    s = []
    fr = [f for f in filas if f["momento"] == "frenado"]
    if fr:
        x = sorted(f["vistas"] for f in fr)
        miles = lambda v: f"{v:,}".replace(",", ".")
        s.append(f"YouTube muestra cada video por tandas. {plural(len(fr), 'video ya se frenó', 'videos ya se frenaron')}: el que menos hizo {miles(x[0])} vistas "
                 f"y el que más {miles(x[-1])}. En el nicho, lo normal es frenarse cerca de 30 mil; el que pasa de 150 mil suele seguir hasta el millón.")
    if len(filas) >= 4:
        o = sorted(filas, key=lambda f: -f["maduras"])
        arriba, resto = o[:max(2, len(o) // 3)], o[max(2, len(o) // 3):]
        com = set.intersection(*(set(f["ingredientes"]) for f in arriba))
        solo = [k for k in INGREDIENTES if k in com and sum(k in f["ingredientes"] for f in resto) <= len(resto) / 3]
        if solo:
            s.append(f"Lo que tienen los {len(arriba)} mejores y casi ningún otro: " + " y ".join(INGREDIENTES[k][0].lower() for k in solo) + ".")
        li = [(f["likes"] / f["vistas"], f) for f in filas if f["likes"] and f["vistas"] > 500]
        if len(li) >= 4:
            a = mediana([p for p, f in li if f in arriba])
            b = mediana([p for p, f in li if f in resto], a)
            if a and .7 <= b / a <= 1.4:
                s.append("Los que tuvieron pocas vistas reciben casi los mismos me gusta por vista que los mejores: a quien los ve le gustan parecido, "
                         "la diferencia está en a cuánta gente se los mostró YouTube.")
    if sum(f["retencion"] is not None for f in filas) < 4:
        s.append("Falta la retención de cada video para saber si la gente se va al principio o si el tema no atrae.")
    return s


def redactar(filas, formatos, ex):
    s = []
    if filas:
        b = max(filas, key=lambda f: f["y"])
        s.append(f"El que mejor rinde es «{re.sub(r'#.*', '', b['titulo']).strip()}»: {str(b['veces']).replace('.', ',')} veces lo normal del canal.")
    propios = {k: c for k, c in formatos.items() if c["propios"] >= 3}
    if len(propios) >= 2:
        o = sorted(propios, key=lambda k: -propios[k]["efecto"])
        s.append(f"En nuestro canal va mejor {FORMATOS[o[0]].lower()} y peor {FORMATOS[o[-1]].lower()}.")
    else:
        s.append("Todavía hay pocos videos propios por formato: por ahora manda lo que muestra el nicho.")
    if ex:
        s.append(f"De los títulos que el predictor elige, explota el {ex['explotan_elegidos']:.0%}; al azar, el {ex['explotan_al_azar']:.0%}.")
    return s
