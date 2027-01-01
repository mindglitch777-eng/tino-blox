"""De dónde salen los datos. Prueba la API oficial, después el RSS público y, si nada responde, avisa y no inventa."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from .comun import entero

API = "https://www.googleapis.com/youtube/v3/"
RSS = "https://www.youtube.com/feeds/videos.xml?"
SIN_ARREGLO = {"quotaExceeded", "keyInvalid", "accessNotConfigured", "forbidden", "badRequest", "API key not valid"}


class SinDatos(Exception):
    """La fuente no respondió nada que sirva."""


def bajar(url, espera=(1, 4)):
    """Baja una dirección con reintentos. Los errores 4xx no se reintentan, salvo 429."""
    for i in range(len(espera) + 1):
        try:
            pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; medidor/1.0)"})
            with urllib.request.urlopen(pedido, timeout=25) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise
            fallo = e
        except OSError as e:
            fallo = e
        if i < len(espera):
            time.sleep(espera[i])
    raise fallo


def segundos(iso):
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else None


class Api:
    nombre = "API de YouTube"

    def __init__(self, clave=None, bajar=bajar):
        self.clave, self.bajar, self.gasto = clave or os.environ.get("YT_API_KEY", ""), bajar, 0
        if not self.clave:
            raise SinDatos("falta el secreto YT_API_KEY")

    def pedir(self, recurso, **q):
        self.gasto += 1
        try:
            return json.loads(self.bajar(API + recurso + "?" + urllib.parse.urlencode({**q, "key": self.clave})))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            try:
                motivo = json.loads(e.read())["error"]["errors"][0]["reason"]
            except Exception:
                motivo = str(e.code)
            raise SinDatos(f"YouTube rechazó {recurso}: {motivo}") from None   # nunca mostrar la dirección: lleva la clave
        except ValueError:
            raise SinDatos(f"YouTube respondió algo ilegible en {recurso}") from None
        except OSError as e:
            raise SinDatos(f"sin conexión con YouTube ({type(e).__name__})") from None

    def lotes(self, recurso, parte, ids):
        ids = list(dict.fromkeys(ids))
        trozos = [ids[i:i + 50] for i in range(0, len(ids), 50)]
        with ThreadPoolExecutor(5) as ex:
            for r in ex.map(lambda t: self.pedir(recurso, part=parte, id=",".join(t)), trozos):
                yield from r.get("items", [])

    def videos(self, ids):
        sal = {}
        for v in self.lotes("videos", "snippet,statistics,contentDetails", ids):
            s, e = v.get("snippet", {}), v.get("statistics", {})
            vistas = entero(e.get("viewCount"))
            if vistas is None or not s.get("publishedAt"):
                continue
            sal[v["id"]] = {"titulo": s.get("title", ""), "canal": s.get("channelId"), "publicado": s["publishedAt"],
                            "dura": segundos(v.get("contentDetails", {}).get("duration")), "vistas": vistas,
                            "likes": entero(e.get("likeCount")), "comentarios": entero(e.get("commentCount")),
                            "idioma": (s.get("defaultAudioLanguage") or s.get("defaultLanguage") or "")[:2]}
        return sal

    def canales(self, ids):
        return {c["id"]: {"nombre": c["snippet"]["title"], "subs": entero(c["statistics"].get("subscriberCount")),
                          "vistas": entero(c["statistics"].get("viewCount")), "videos": entero(c["statistics"].get("videoCount"))}
                for c in self.lotes("channels", "snippet,statistics", ids) if "statistics" in c}

    def ids_de(self, canal, paginas=1):
        """Shorts recientes del canal. UUSH es la lista de Shorts; si no existe, la de todos los videos (UU)."""
        for pref in ("UUSH", "UU"):
            ids, tok = [], None
            for _ in range(paginas):
                r = self.pedir("playlistItems", part="contentDetails", playlistId=pref + canal[2:], maxResults=50,
                               **({"pageToken": tok} if tok else {}))
                ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
                tok = r.get("nextPageToken")
                if not tok:
                    break
            if ids:
                return ids
        return []

    def traer(self, canales, paginas=1):
        with ThreadPoolExecutor(5) as ex:
            listas = list(ex.map(lambda c: self.ids_de(c, paginas), canales))
        return self.canales(canales), self.videos(i for l in listas for i in l)

    def buscar(self, consultas, desde):
        ids = []
        for q in consultas:
            r = self.pedir("search", part="id", q=q, type="video", videoDuration="short", order="viewCount", maxResults=50,
                           publishedAfter=desde, relevanceLanguage="es")
            ids += [i["id"]["videoId"] for i in r.get("items", []) if "videoId" in i.get("id", {})]
        return self.videos(ids)


class Feed:
    """RSS público: los últimos 15 videos con sus vistas. No trae duración ni suscriptores, pero no necesita clave."""
    nombre = "RSS público"
    N = {"a": "http://www.w3.org/2005/Atom", "y": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}

    def __init__(self, bajar=bajar, esperas=(6, 20)):
        self.bajar, self.esperas, self.fallos = bajar, esperas, set()

    def uno(self, canal):
        for q in ("playlist_id=UUSH" + canal[2:], "channel_id=" + canal):
            try:
                x = ET.fromstring(self.bajar(RSS + q))
            except (OSError, ET.ParseError) as e:
                self.fallos.add(f"error {e.code}" if isinstance(e, urllib.error.HTTPError) else type(e).__name__)
                continue
            sal = {}
            for e in x.findall("a:entry", self.N):
                vid, pub = e.findtext("y:videoId", None, self.N), e.findtext("a:published", None, self.N)
                est, lik = e.find(".//m:statistics", self.N), e.find(".//m:starRating", self.N)
                vistas = entero(est.get("views")) if est is not None else None
                if vid and pub and vistas is not None:
                    sal[vid] = {"titulo": e.findtext("a:title", "", self.N), "canal": canal, "publicado": pub, "dura": None,
                                "vistas": vistas, "likes": entero(lik.get("count")) if lik is not None else None,
                                "comentarios": None, "idioma": ""}
            if sal:
                return x.findtext("a:author/a:name", "", self.N), sal
        return None

    def traer(self, canales, paginas=1):
        bien, faltan = {}, list(canales)
        for espera in (0,) + tuple(self.esperas):      # el RSS a veces contesta 404 o 500 y al rato anda: se insiste con los que faltan
            time.sleep(espera)
            with ThreadPoolExecutor(4) as ex:
                bien.update({c: x for c, x in zip(faltan, ex.map(self.uno, faltan)) if x})
            faltan = [c for c in canales if c not in bien]
            if not faltan:
                break
        if not bien:
            raise SinDatos(f"el RSS de YouTube no respondió para ningún canal ({', '.join(sorted(self.fallos)) or 'vacío'})")
        return ({c: {"nombre": x[0], "subs": None, "vistas": None, "videos": None} for c, x in bien.items()},
                {i: v for x in bien.values() for i, v in x[1].items()})

    def buscar(self, consultas, desde):
        raise SinDatos("el RSS no permite buscar")


def disponibles():
    for f in (Api, Feed):
        try:
            yield f()
        except SinDatos as e:
            yield e


def primera(tarea, fuentes=None):
    """Corre tarea(fuente) en la primera que responda. Devuelve (resultado, nombre, motivos de las que fallaron)."""
    motivos = []
    for f in (disponibles() if fuentes is None else fuentes):
        if isinstance(f, Exception):
            motivos.append(str(f))
            continue
        try:
            return tarea(f), f.nombre, motivos
        except SinDatos as e:
            motivos.append(str(e))
    raise SinDatos("; ".join(motivos) or "no hay fuentes")
