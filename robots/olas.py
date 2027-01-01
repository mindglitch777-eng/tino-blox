"""Robot 4, olero. Mira qué ingredientes usan los canales del nicho, cuáles están entrando o saliendo y cuáles hacen explotar a los chicos.

Dos trampas que evita:
- contar videos por semana engaña, porque de las semanas viejas hay menos videos guardados: se compara qué parte de lo suyo publica cada canal;
- lo que le funciona a un canal de 5 millones no dice mucho sobre uno de 200: para recomendar se miran los canales chicos.
"""
from collections import defaultdict
from itertools import combinations

from .comun import INGREDIENTES, ahora, guardar, ingredientes, leer, log2, mediana, palabras
from .radar import preparar

CHICO = 150000        # vistas normales de un canal chico
EXPLOTA = 8           # veces lo normal para contarlo como explosión
PRUDENCIA = 12        # videos de mentira, con suerte normal, que se suman a cada cuenta para no creerle a 3 casos


def rinde(fs):
    """Efecto en log2, un voto por canal y achicado si hay pocos canales."""
    pc = defaultdict(list)
    for f in fs:
        pc[f["cid"]].append(f["y"])
    c = len(pc)
    return round(sum(mediana(x) for x in pc.values()) / c * c / (c + 4), 3) if c else 0.0


def fase(filas, tiene):
    """Compara, canal por canal, qué parte de sus videos usó el ingrediente en 10 días contra los 30 anteriores."""
    a, b = defaultdict(list), defaultdict(list)
    for f in filas:
        if f["dias"] <= 10:
            a[f["cid"]].append(tiene(f))
        elif f["dias"] <= 40:
            b[f["cid"]].append(tiene(f))
    cs = [c for c in a if len(a[c]) >= 3 and len(b.get(c, [])) >= 3]
    if len(cs) < 8:
        return {"fase": "sin datos", "antes": None, "hoy": None, "suben": 0, "bajan": 0}
    p = [(sum(b[c]) / len(b[c]), sum(a[c]) / len(a[c])) for c in cs]
    antes, hoy = (sum(x[i] for x in p) / len(p) for i in (0, 1))
    suben, bajan = sum(y > x + .03 for x, y in p), sum(y < x - .03 for x, y in p)
    f = "quieta"
    if hoy > antes * 1.25 and suben >= bajan + 3:
        f = "nace" if antes < .02 else "sube"
    elif hoy < antes * .75 and bajan >= suben + 3:
        f = "baja"
    return {"fase": f, "antes": round(antes, 3), "hoy": round(hoy, 3), "suben": suben, "bajan": bajan}


def explosiones(fs, azar):
    """Chance de explotar en un canal chico, con prudencia: con pocos casos queda cerca de lo normal."""
    k = sum(f["veces"] >= EXPLOTA for f in fs)
    return {"videos": len(fs), "canales": len({f["cid"] for f in fs}), "explotaron": k, "chance": round((k + PRUDENCIA * azar) / (len(fs) + PRUDENCIA), 3)}


def medir(filas, claves, azar, dias=28):
    tiene = lambda f: claves <= f["ing"]
    fs = [f for f in filas if tiene(f) and f["dias"] <= dias]
    ch = [f for f in fs if f["base"] < CHICO]
    ej = sorted((f for f in fs if f["dias"] <= 21 and f["veces"] >= 3), key=lambda f: (f["base"] >= CHICO, -f["veces"]))[:3]
    return {"claves": sorted(claves), "nombre": " + ".join(INGREDIENTES[k][0] for k in INGREDIENTES if k in claves), "videos": len(fs),
            "canales": len({f["cid"] for f in fs}), "efecto": rinde(fs), "chicos": explosiones(ch, azar), **fase(filas, tiene),
            "ejemplos": [{k: f[k] for k in ("id", "titulo", "canal", "vistas", "veces")} for f in ej]}


def examen(filas):
    """¿Elegir por ingrediente sirve? Aprende con lo viejo y mira si en canales chicos los elegidos de la semana siguiente explotaron más."""
    ele, tot = [0, 0], [0, 0]
    for w in range(4):
        fut = [f for f in filas if f["base"] < CHICO and w * 7 < f["dias"] <= w * 7 + 7]
        pas = [f for f in filas if f["base"] < CHICO and w * 7 + 7 < f["dias"] <= w * 7 + 35]
        if len(fut) < 10 or len(pas) < 30:
            continue
        az = sum(f["veces"] >= EXPLOTA for f in pas) / len(pas)
        ch = {k: explosiones([f for f in pas if k in f["ing"]], az)["chance"] for k in INGREDIENTES}
        orden = sorted(fut, key=lambda f: -max((ch[k] for k in f["ing"]), default=az))[:max(3, len(fut) // 4)]
        for s, xs in ((ele, orden), (tot, fut)):
            s[0] += sum(f["veces"] >= EXPLOTA for f in xs)
            s[1] += len(xs)
    if tot[1] < 40:
        return None
    return {"elegidos": round(ele[0] / ele[1], 3), "al_azar": round(tot[0] / tot[1], 3), "probados": tot[1]}


def frases(filas):
    """Comienzos de título que varios canales empezaron a usar hace poco: así se ve una ola antes de ponerle nombre."""
    hoy, antes = defaultdict(list), defaultdict(set)
    for f in filas:
        k = palabras(f["titulo"], True)
        for m in (3, 4):
            x = " ".join(k[:m])
            if len(k) > m and f["dias"] <= 10:
                hoy[x].append(f)
            elif len(k) > m and f["dias"] <= 40:
                antes[x].add(f["cid"])
    sal = []
    for x, fs in hoy.items():
        c = {f["cid"] for f in fs}
        if len(c) >= 3 and len(c) > len(antes[x]):
            b = max(fs, key=lambda f: f["veces"])
            sal.append({"frase": x, "canales": len(c), "antes": len(antes[x]), "efecto": rinde(fs),
                        "ejemplo": {k: b[k] for k in ("id", "titulo", "canal", "vistas", "veces")}})
    sal.sort(key=lambda x: (-x["canales"] + x["antes"], -x["efecto"]))
    return [x for i, x in enumerate(sal) if not any(x["frase"] in y["frase"] or y["frase"] in x["frase"] for y in sal[:i])][:8]


def correr():
    filas = preparar()[3]
    for f in filas:
        f["ing"] = set(ingredientes(f["titulo"]))
        f["y"] = max(-4.0, min(4.0, log2(max(f["veces"], .03))))
    ch = [f for f in filas if f["base"] < CHICO and f["dias"] <= 28]
    azar = sum(f["veces"] >= EXPLOTA for f in ch) / max(1, len(ch))
    solos = [medir(filas, {k}, azar) for k in INGREDIENTES]
    pares = [medir(filas, set(p), azar) for p in combinations(INGREDIENTES, 2)]
    pares = [p for p in pares if p["canales"] >= 4]
    for o in solos + pares:
        o["ventaja"] = round(log2(max(o["chicos"]["chance"], .01) / max(azar, .01)), 3)
    solos.sort(key=lambda o: -o["ventaja"])
    pares.sort(key=lambda o: (-o["ventaja"], -o["efecto"]))
    ex = examen(filas)
    # El peso sale del examen: si elegir por ingrediente no mejora al azar, casi no cuenta en las decisiones.
    peso = round(max(.1, min(.6, log2(max(ex["elegidos"], .01) / max(ex["al_azar"], .01)) * .4)), 2) if ex else .1
    guardar("olas.json", {"hecho": ahora().isoformat(timespec="minutes"), "azar_chicos": round(azar, 3), "peso": peso, "examen": ex,
                          "olas": solos, "mezclas": pares[:12], "frases": frases(filas)})
    m = solos[0]
    return f"{len(filas)} videos leídos; lo que más hace explotar a canales chicos: {m['nombre'].lower()} ({m['chicos']['explotaron']} de {m['chicos']['videos']})", []


def ventaja(titulo, olas=None):
    """Cuánto suma o resta un título por sus ingredientes, ya pesado por la confianza del examen."""
    o = olas if olas is not None else leer("olas.json", {})
    v = {x["claves"][0]: x["ventaja"] for x in o.get("olas", [])}
    xs = sorted((v.get(k, 0) for k in ingredientes(titulo)), reverse=True)[:2]
    return round(o.get("peso", 0) * (sum(xs) / len(xs) if xs else 0), 3)
