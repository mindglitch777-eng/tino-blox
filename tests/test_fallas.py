"""Pruebas de falla: se rompe a propósito cada pieza y se exige que el sistema siga en pie sin inventar datos."""
import datetime as dt
import io
import json
import urllib.error

import pytest

from robots import aprender, control, correr, fuentes, guion, ideas, medir, olas, panel, radar, retencion, vigia
from robots.comun import CANAL, ahora, fecha, guardar, leer, parecido, ruta


def http(codigo, motivo="x"):
    cuerpo = json.dumps({"error": {"errors": [{"reason": motivo}]}}).encode()
    return urllib.error.HTTPError("https://x/?key=SECRETA", codigo, "no", {}, io.BytesIO(cuerpo))


def api(responde):
    def bajar(url, **k):
        r = responde(url)
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, bytes) else json.dumps(r).encode()
    return fuentes.Api("SECRETA", bajar)


def sana(vistas=30000, subs=250):
    """Un YouTube de mentira que contesta bien."""
    def r(url):
        if "/channels" in url:
            return {"items": [{"id": CANAL, "snippet": {"title": "TinoBlox"},
                               "statistics": {"subscriberCount": str(subs), "viewCount": "70000", "videoCount": "6"}}]}
        if "/playlistItems" in url:
            return {"items": [{"contentDetails": {"videoId": "nuevo1"}}]}
        return {"items": [{"id": "nuevo1", "snippet": {"title": "Mi Maestra NUEVA", "channelId": CANAL, "publishedAt": ahora().isoformat()},
                           "contentDetails": {"duration": "PT1M45S"}, "statistics": {"viewCount": str(vistas), "likeCount": "9"}}]}
    return r


class Tiempo:
    def __init__(self, mp):
        self.mp = mp

    def mas(self, **k):
        self.mp.setenv("TINO_AHORA", (ahora() + dt.timedelta(**k)).isoformat())


# ---------- la fuente falla ----------

@pytest.mark.parametrize("roto", [http(403, "quotaExceeded"), http(400, "keyInvalid"), http(500), TimeoutError(), ConnectionResetError(),
                                  b"<html>no soy json</html>", b"", {}, {"items": []}, {"items": [{"id": CANAL}]}])
def test_fuente_rota_no_toca_los_datos(mesa, monkeypatch, roto):
    monkeypatch.setattr(fuentes.time, "sleep", lambda s: None)
    antes = ruta("canal.json").read_text()
    with pytest.raises(Exception) as e:
        medir.propio([api(lambda u: roto)])
    assert "SECRETA" not in str(e.value)
    assert ruta("canal.json").read_text() == antes


def test_si_la_api_cae_usa_el_rss(mesa):
    xml = f"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/">
    <author><name>TinoBlox</name></author><entry><yt:videoId>rss1</yt:videoId><title>Uno</title><published>{ahora().isoformat()}</published>
    <media:group><media:community><media:starRating count="5"/><media:statistics views="321"/></media:community></media:group></entry></feed>"""
    texto, notas = medir.propio([api(lambda u: http(403, "quotaExceeded")), fuentes.Feed(lambda u, **k: xml.encode())])
    assert "RSS" in texto and "quotaExceeded" in notas[0]
    assert leer("canal.json")["videos"]["rss1"]["medidas"][-1][1:3] == [321, 5]


def test_nicho_a_medias_no_pisa_lo_bueno(mesa, monkeypatch):
    Tiempo(monkeypatch).mas(days=2)
    antes = ruta("nicho.json").read_text()
    with pytest.raises(fuentes.SinDatos):
        medir.nicho([api(sana())])
    assert ruta("nicho.json").read_text() == antes


def test_reintenta_los_cortes_pero_no_los_rechazos(monkeypatch):
    n = []
    monkeypatch.setattr(fuentes.time, "sleep", lambda s: None)
    monkeypatch.setattr(fuentes.urllib.request, "urlopen", lambda *a, **k: n.append(1) or (_ for _ in ()).throw(TimeoutError()))
    with pytest.raises(TimeoutError):
        fuentes.bajar("https://x")
    assert len(n) == 3
    n.clear()
    monkeypatch.setattr(fuentes.urllib.request, "urlopen", lambda *a, **k: n.append(1) or (_ for _ in ()).throw(http(403)))
    with pytest.raises(urllib.error.HTTPError):
        fuentes.bajar("https://x")
    assert len(n) == 1


# ---------- los archivos se rompen ----------

@pytest.mark.parametrize("nombre", ["canal.json", "nicho.json", "nuevos.json", "radar.json", "aprendizaje.json", "modelo.json", "ideas.json",
                                    "usadas.json", "alertas.json", "salud.json", "partituras.json", "olas.json", "retencion.json", "base.json.gz", "semillas.json"])
@pytest.mark.parametrize("dano", ["borrado", "cortado"])
def test_un_archivo_danado_no_frena_la_corrida(mesa, monkeypatch, nombre, dano):
    p = ruta(nombre)
    if dano == "borrado":
        p.unlink(missing_ok=True)
    else:
        p.write_bytes(p.read_bytes()[:40] if p.exists() else b'{"a":')
    monkeypatch.setattr(medir, "primera", lambda t, f=None: fuentes_ok(t))
    correr.main()
    e = json.loads(ruta("estado.json").read_text())
    assert e["hecho"] and "robots" in e


def fuentes_ok(tarea):
    return fuentes.primera(tarea, [api(sana())])


def test_archivo_cortado_se_recupera_de_la_copia(mesa):
    guardar("canal.json", leer("canal.json"))
    ruta("canal.json").write_text('{"canal": [[')
    assert leer("canal.json")["videos"]


def test_guardar_no_deja_archivos_a_medias(mesa):
    antes = ruta("canal.json").read_text()
    with pytest.raises((TypeError, ValueError)):
        guardar("canal.json", {"x": float("nan")})
    assert ruta("canal.json").read_text() == antes


# ---------- los robots se caen ----------

def test_cada_robot_puede_caerse_sin_arrastrar_a_los_demas(mesa):
    def explota():
        raise RuntimeError("boom")
    for k in range(len(correr.ROBOTS)):
        ruta("salud.json").unlink(missing_ok=True)
        lista = [(n, explota if j == k else (lambda: ("ok", []))) for j, (n, _) in enumerate(correr.ROBOTS)]
        assert correr.main(lista) == 0
        s = leer("salud.json")["robots"]
        assert [n for n, d in s.items() if not d["bien"]] == [correr.ROBOTS[k][0]]


def test_a_la_tercera_falla_avisa(mesa):
    def explota():
        raise RuntimeError("boom")
    assert [correr.main([("medidor", explota)]) for _ in range(3)] == [0, 0, 1]
    assert any("medidor" in a["texto"] and a["nivel"] == "grave" for a in vigia.revisar())
    assert correr.main([("medidor", lambda: ("ok", []))]) == 0


def test_correr_dos_veces_no_duplica(mesa):
    f = [api(sana())]
    medir.propio(f)
    a = leer("canal.json")
    medir.propio(f)
    assert leer("canal.json") == a


# ---------- los números vienen raros ----------

def test_videos_con_datos_raros(mesa):
    n = leer("nicho.json")
    c = next(iter(n["canales"]))
    base = {"canal": c, "publicado": ahora().isoformat(), "likes": None, "comentarios": None, "idioma": ""}
    n["videos"] |= {"r0": {**base, "titulo": "", "vistas": 0, "dura": None}, "r1": {**base, "titulo": "😂" * 60, "vistas": 10 ** 12, "dura": 0},
                    "r2": {**base, "titulo": None, "vistas": 5, "dura": 99999}}
    guardar("nicho.json", n)
    radar.correr()
    aprender.correr()


def test_el_vigia_ve_vistas_que_bajan_dias_sin_videos_y_datos_viejos(mesa, monkeypatch):
    c = leer("canal.json")
    c["canal"].append([ahora().isoformat(), 200, 1000, 5])
    guardar("canal.json", c)
    assert any("Bajaron" in a["texto"] for a in vigia.revisar())
    Tiempo(monkeypatch).mas(days=3)
    t = " ".join(a["texto"] for a in vigia.revisar())
    assert "12 horas" in t and "nicho" in t


# ---------- las decisiones ----------

def mundo(mesa, mejor, n=48, semilla=1):
    """Publica n videos en un canal imaginario donde el formato `mejor` rinde 4 veces más que los otros."""
    import random
    rnd = random.Random(semilla)
    t = {"A": "Mi CRUSH número", "B": "Mi abuela número", "C": "Mi maestra número", "D": "Gano un millón número"}
    t0 = ahora()
    vs = {}
    for i in range(n):
        f = "ABCD"[i % 4]
        v = int(5000 * (4 if f == mejor else 1) * 2 ** rnd.gauss(0, 1.6))
        vs[f"v{i}"] = {"titulo": f"{t[f]} {i}", "publicado": (t0 - dt.timedelta(days=30, hours=i)).isoformat(), "dura": 105,
                       "medidas": [[t0.isoformat(), v, 1, 1]]}
    guardar("canal.json", {"canal": [], "videos": vs})


@pytest.mark.parametrize("mejor", list("ABCD"))
def test_aprende_cual_formato_funciona(mesa, mejor):
    radar.correr()
    mundo(mesa, mejor)
    aprender.correr()
    fs = {f: c for f, c in leer("aprendizaje.json")["formatos"].items() if f in "ABCD"}
    assert max(fs, key=lambda f: fs[f]["efecto"]) == mejor
    suma = {f: sum(ideas.repartir(fs, 21, 3, s)[f] for s in range(30)) / 30 for f in fs}
    assert max(suma, key=suma.get) == mejor and suma[mejor] >= 7
    assert min(suma.values()) >= 3                                    # nunca abandona del todo un formato


def test_un_solo_exito_no_lo_marea(mesa):
    radar.correr()
    c = leer("canal.json")
    x = next(iter(c["videos"].values()))
    x["medidas"][-1][1] = 50_000_000
    guardar("canal.json", c)
    aprender.correr()
    assert all(abs(v["efecto"]) < 1.6 for v in leer("aprendizaje.json")["formatos"].values())


def test_el_reparto_nunca_repite_formato_seguido():
    for s in range(200):
        t = {f: {"efecto": e, "duda": .8} for f, e in zip("ABCD", (3, 0, -1, -3))}
        cupo = ideas.repartir(t, 21, 3, s)
        o = ideas.ordenar(cupo, s)
        assert len(o) == 21 and all(a != b for a, b in zip(o, o[1:]))


def test_descarta_premisas_repetidas(mesa):
    guardar("semillas.json", [{"formato": "C", "titulo": t, "escala": "a, b, c", "pista": "p"} for t in
                              ("Mi Maestra PROHIBIÓ La CALCULADORA En El Examen", "Mi Maestra PROHIBIÓ Los LÁPICES... Y Aprobé Igual",
                               "Mi Maestra Adoptó Un VOLCÁN... Y Nos Tocó Bañarlo")])
    d = {e["titulo"]: e["descartada"] for e in ideas.evaluar()}
    assert [bool(x) for x in d.values()].count(True) == 2 and d["Mi Maestra Adoptó Un VOLCÁN... Y Nos Tocó Bañarlo"] is None


def test_calendario_del_plan():
    f = lambda s: ideas.semana_siguiente(dt.datetime.fromisoformat(s), "2027-01-10").isoformat()
    assert f("2026-12-31T07:00") == "2027-01-10"
    assert f("2027-01-08T05:42") == "2027-01-10"      # viernes temprano: la tarea diaria lee la que viene
    assert f("2027-01-08T09:00") == "2027-01-17"
    assert f("2027-01-10T12:00") == "2027-01-17"      # domingo


def test_la_semana_cerrada_pasa_a_usadas_y_no_se_repite(mesa, monkeypatch):
    aprender.correr(), ideas.correr()
    a = leer("ideas.json")
    assert len(a["plan"]) == 21 and a["semana"] == "2027-01-10"
    assert len(a["banco"]) == a["libres"] - 21 and not {x["titulo"] for x in a["banco"]} & {x["titulo"] for x in a["plan"]}
    monkeypatch.setenv("TINO_AHORA", "2027-01-08T11:00:00+00:00")
    ideas.correr()
    assert leer("ideas.json")["plan"] == a["plan"]
    monkeypatch.setenv("TINO_AHORA", "2027-01-08T15:00:00+00:00")
    ideas.correr()
    b = leer("ideas.json")
    assert b["semana"] == "2027-01-17" and not {p["titulo"] for p in a["plan"]} & {p["titulo"] for p in b["plan"]}


def test_sin_premisas_avisa_y_no_se_cae(mesa):
    guardar("semillas.json", [])
    ideas.correr(), guion.correr(), panel.correr()
    assert leer("ideas.json")["plan"] == []
    assert any("premisas" in a["texto"] for a in vigia.revisar())


def test_formatos_y_etapas():
    from robots.comun import etapa, formato
    assert [formato(t) for t in ("Mi maestra dijo que tenemos once dedos", "Mi Maestra Dijo Que No Podíamos HABLAR", "Mi maestra dijo que no se sumar",
                                 "En este pueblo mi maestra dijo que no")] == ["F", "C", "C", "E"]
    assert [etapa(*x) for x in ((900, "midiendo"), (4000,), (26000,), (200000,), (2000000,))] == [
        "en prueba", "no pasó la prueba", "tope de la prueba", "cruzando", "explotó"]


def test_partitura_completa():
    for e in guion.ESTRUCTURAS:
        p = guion.partitura({"titulo": "T", "formato": "A", "escala": "uno", "pista": "la llave"}, 105, estructura=e)
        assert p["partes"][-1]["hasta"] == pytest.approx(105, abs=.2) and p["partes"][-1]["escenas"] == "33", e
        assert "{" not in json.dumps([x["que"] for x in p["partes"]])
        assert all(x["abierta"] for x in p["partes"][:-1])


def test_las_estructuras_no_se_repiten_tres_veces():
    import random
    for s in range(100):
        rnd = random.Random(s)
        u = guion.repartir_estructuras([{"formato": rnd.choice("ABCDE")} for _ in range(21)])
        assert all(len(set(u[i:i + 3])) > 1 for i in range(19))


BUENO = "# Mi Maestra Perdió La LLAVE\n" + "\n".join(
    f"{i}|{'M' if i % 4 == 0 else 'N'}|" + ("Mi maestra perdió la llave de la escuela." if i == 1 else "Suscríbete, la llave era de chocolate." if i == 33
                                         else f"Pasó la cosa número {i}. Fue muy raro para todos.") for i in range(1, 34))


@pytest.mark.parametrize("rompe,dice", [
    (lambda s: s, None), (lambda s: "", "no encuentro"), (lambda s: s.replace("1|N|Mi", "1|N|Había una vez en un lugar muy lejano que nadie conoce ni quiere conocer nunca mi", 1), "primera frase"),
    (lambda s: "\n".join(s.splitlines()[:20]), "palabras"), (lambda s: s.replace("chocolate", "Roblox"), "no van"),
    (lambda s: s.replace("# Mi", "# " + "Mi " * 50), "caracteres"), (lambda s: s.replace("\n9|", "\n99|"), "salteadas"),
    (lambda s: s.replace("la llave era de chocolate", "adiós"), "pista")])
def test_el_inspector_frena_guiones_malos(rompe, dice):
    g, _, _ = control.revisar(rompe(BUENO))
    assert ((not g) if dice is None else any(dice in x for x in g)), g


def test_el_inspector_detecta_guiones_copiados():
    assert any("repite" in x for x in control.revisar(BUENO, [("viejo", BUENO)])[0])


def test_parecido():
    assert parecido("Mi maestra prohibió los lápices", "mi MAESTRA prohibio los lapices 😂 #roblox") == 1
    assert parecido("", "x") == 0


def test_una_vuelta_completa(mesa, monkeypatch):
    """Tres días seguidos de principio a fin con un YouTube de mentira."""
    vistas = [100]
    monkeypatch.setattr(medir, "primera", lambda t, f=None: fuentes.primera(t, [api(sana(vistas[0]))]))
    robots = [(n, t if n != "nicho" else lambda: ("ok", [])) for n, t in correr.ROBOTS]
    for _ in range(6):
        Tiempo(monkeypatch).mas(hours=12)
        vistas[0] += 900
        assert correr.main(robots) == 0
    e = leer("estado.json")
    assert e["videos"][0]["id"] == "nuevo1" and len(e["plan"]) == 21
    assert [x[1] for x in leer("canal.json")["videos"]["nuevo1"]["medidas"]] == sorted(x[1] for x in leer("canal.json")["videos"]["nuevo1"]["medidas"])
    assert fecha(e["hecho"]) == ahora().replace(second=0, microsecond=0)


def test_las_citas_de_mas_no_repiten_trabajo(mesa, monkeypatch):
    n = []
    robots = [("medidor", lambda: n.append(1) or ("ok", []))]
    monkeypatch.setenv("EVENTO", "schedule")
    for minutos in (0, 30, 60, 60):                # a los 0, 30, 90 y 150 minutos
        Tiempo(monkeypatch).mas(minutes=minutos)
        correr.main(robots)
    assert len(n) == 2
    monkeypatch.setenv("EVENTO", "push")
    correr.main(robots)
    assert len(n) == 3


def test_el_rss_insiste_cuando_contesta_404(monkeypatch):
    monkeypatch.setattr(fuentes.time, "sleep", lambda s: None)
    n = []

    def bajar(url, **k):
        n.append(url)
        if len(n) < 4:
            raise http(404)
        return (f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/">'
                f'<entry><yt:videoId>a</yt:videoId><title>t</title><published>{ahora().isoformat()}</published>'
                f'<media:group><media:community><media:statistics views="7"/></media:community></media:group></entry></feed>').encode()
    assert fuentes.Feed(bajar).traer([CANAL])[1]["a"]["vistas"] == 7
    with pytest.raises(fuentes.SinDatos, match="error 404"):
        fuentes.Feed(lambda u, **k: (_ for _ in ()).throw(http(404))).traer([CANAL])


def test_si_la_medicion_fallo_la_proxima_cita_reintenta(mesa, monkeypatch):
    def explota():
        raise RuntimeError("boom")
    n = []
    monkeypatch.setenv("EVENTO", "schedule")
    correr.main([("medidor", explota)])
    Tiempo(monkeypatch).mas(minutes=30)
    correr.main([("medidor", lambda: n.append(1) or ("ok", []))])
    assert n


# ---------- olas, retención y lectura honesta de nuestros números ----------

def nicho_falso(mesa, titulo):
    """12 canales chicos: cada uno con videos parejos; `titulo(canal, k, dias)` decide cómo se llama cada video."""
    t, vs = ahora(), {}
    for c in range(12):
        for k in range(20):
            d = 1 + k * 1.9
            x, veces = titulo(c, k, d)
            vs[f"{c}-{k}"] = {"titulo": x, "canal": f"c{c}", "publicado": (t - dt.timedelta(days=d)).isoformat(), "dura": 100,
                              "vistas": int(5000 * veces), "likes": 1, "comentarios": None, "idioma": "es"}
    guardar("nicho.json", {"medido": t.isoformat(), "canales": {f"c{c}": {"nombre": f"C{c}"} for c in range(12)}, "videos": vs})
    olas.correr()
    return {o["claves"][0]: o for o in leer("olas.json")["olas"]}


def test_ve_la_ola_que_sube_y_la_que_baja(mesa):
    o = nicho_falso(mesa, lambda c, k, d: ("En este pueblo algo" if d <= 10 and k % 2 else "Mi crush algo" if d > 10 and k % 2 else "Cosa", 1))
    assert o["pueblo"]["fase"] in ("nace", "sube") and o["crush"]["fase"] == "baja" and o["maestra"]["fase"] == "quieta"


def test_guardar_mas_videos_nuevos_no_parece_una_ola(mesa):
    """El error real del 1/1: de las semanas viejas había menos videos guardados y todo parecía crecer."""
    nicho_falso(mesa, lambda c, k, d: ("En este pueblo algo" if (k + c) % 4 == 0 else "Cosa", 1))
    n = leer("nicho.json")
    n["videos"] = {i: v for i, v in n["videos"].items() if (ahora() - fecha(v["publicado"])).days < 11 or int(i.split("-")[1]) % 8 < 4}
    guardar("nicho.json", n)
    olas.correr()
    assert {x["claves"][0]: x["fase"] for x in leer("olas.json")["olas"]}["pueblo"] == "quieta"


def test_un_golpe_de_suerte_no_es_una_receta(mesa):
    o = nicho_falso(mesa, lambda c, k, d: ("El mejor amigo algo", 400) if (c, k) == (0, 2) else ("Mi maestra algo", 12 if c % 2 else 1) if k % 5 == 0 else ("Cosa", 1))
    assert o["maestra"]["ventaja"] > o["amigo"]["ventaja"] and o["amigo"]["chicos"]["chance"] < .25


def test_las_olas_sin_datos_no_rompen_nada(mesa):
    guardar("nicho.json", {"medido": None, "canales": {}, "videos": {}})
    with pytest.raises(RuntimeError):
        olas.correr()
    assert olas.ventaja("Mi maestra", {}) == 0 and ideas.evaluar()


def test_un_video_frenado_no_se_proyecta_para_arriba():
    g = [[1, .25], [8, .8], [75, 1.0]]
    t = ahora()
    quieto = [[(t - dt.timedelta(hours=h)).isoformat(), v] for h, v in ((48, 25000), (24, 25010), (0, 25020))]
    vivo = [[(t - dt.timedelta(hours=h)).isoformat(), v] for h, v in ((24, 1500), (0, 3000))]
    assert aprender.proyeccion(25020, 4, g, aprender.impulso(quieto)) < 25200 and aprender.momento(25020, 4, aprender.impulso(quieto)) == "frenado"
    assert 5000 < aprender.proyeccion(3000, 2, g, aprender.impulso(vivo)) < 9000 and aprender.momento(3000, 2, aprender.impulso(vivo)) == "creciendo"
    assert aprender.impulso(quieto[-1:]) is None


def test_la_retencion_solo_acepta_datos_creibles(mesa):
    i = next(iter(leer("canal.json")["videos"]))
    n, fuera = retencion.cargar([{"id": i, "pct": 81.2, "seg": 91}, {"id": "ajeno", "pct": 50}, {"id": i, "pct": 9999}, {"id": i, "pct": "x"}, 7, None])
    assert n == 1 and len(fuera) == 5 and leer("retencion.json")["videos"][i]["pct"] == 81.2
    assert retencion.cargar({"error": "sin créditos"}) == (0, [])


def test_la_retencion_inclina_pero_no_manda(mesa):
    vs = list(leer("canal.json")["videos"])[:5]
    radar.correr()
    antes = {f["id"]: f["y"] for f in aprender.resultados()[0]}
    retencion.cargar([{"id": v, "pct": 60 + 10 * k} for k, v in enumerate(vs)])
    dif = [f["y"] - antes[f["id"]] for f in aprender.resultados()[0] if f["retencion"]]
    assert len(dif) >= 4 and max(dif) > 0 > min(dif) and all(abs(d) <= .5 for d in dif)


def test_pide_las_premisas_que_faltan(mesa):
    nicho_falso(mesa, lambda c, k, d: ("Todos fingen algo", 20 if c % 2 else 1) if k % 5 == 0 else ("Cosa", 1))
    e = ideas.encargos([])
    assert e[0]["claves"] == ["fingir"] and e[0]["tenemos"] == 0
    assert not ideas.encargos([{"titulo": "Todos fingen que existo"}] * 3)


def test_el_inspector_marca_donde_se_aburren():
    lento = "# Mi LLAVE\n" + "\n".join(f"{i}|N|Mi llave estaba guardada en aquel lugar de siempre y nadie la miraba nunca" for i in range(1, 31))
    assert any("pasa poco" in x for x in control.revisar(lento)[1]) and any("primeros 10 segundos" in x for x in control.revisar(lento)[1])
    assert any("presentando" in x for x in control.revisar(BUENO.replace("1|N|Mi", "1|N|Hola, mi", 1))[0])


def test_los_totales_a_mano_se_controlan(mesa):
    medir.totales("225", "66884", "8")
    assert leer("canal.json")["canal"][-1][1:] == [225, 66884, 8]
    for malo in (("225", "3", "8"), ("-1", "70000", "8"), ("x", "70000", "8")):
        with pytest.raises(ValueError):
            medir.totales(*malo)
    assert leer("canal.json")["canal"][-1][1:] == [225, 66884, 8]


def test_ningun_formato_ocupa_la_semana():
    """Aunque uno parezca imbatible, seis por semana es el máximo: pocos datos, y YouTube castiga lo repetido."""
    f = {k: {"efecto": 3 if k == "F" else 0, "duda": .5} for k in "ABCDEF"}
    assert all(ideas.repartir(f, 21, 2, s, 6)["F"] == 6 and sum(ideas.repartir(f, 21, 2, s, 6).values()) == 21 for s in range(40))
