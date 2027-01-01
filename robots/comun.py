"""Lo que comparten todos los robots: archivos a prueba de cortes, fechas, clasificación de títulos."""
import datetime as dt
import json
import math
import os
import re
import statistics as st
import unicodedata
from pathlib import Path

RAIZ = Path(os.environ.get("TINO_RAIZ", Path(__file__).resolve().parent.parent))
CANAL = "UCCi2Tk7zbY1k7YrjSWg1ceA"
AR = dt.timezone(dt.timedelta(hours=-3))


def ahora():
    """Hora actual en UTC. TINO_AHORA la fija en las pruebas."""
    f = os.environ.get("TINO_AHORA")
    return fecha(f) if f else dt.datetime.now(dt.timezone.utc)


def fecha(s):
    d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def edad(publicado, cuando=None):
    """Días entre la publicación y `cuando` (por defecto, ahora)."""
    return ((cuando or ahora()) - fecha(publicado)).total_seconds() / 86400


def ruta(nombre):
    return RAIZ / "datos" / nombre


def leer(nombre, defecto=None):
    """Lee datos/<nombre>. Si está roto usa la copia .bak; si tampoco sirve, el valor por defecto."""
    for p in (ruta(nombre), ruta(nombre + ".bak")):
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return defecto


def guardar(nombre, dato):
    """Escribe completo o no escribe: nunca queda un archivo a medias. La versión sana anterior pasa a .bak."""
    p = ruta(nombre)
    p.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(dato, ensure_ascii=False, indent=1, allow_nan=False)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(texto + "\n", encoding="utf-8")
    if p.exists():
        try:
            json.loads(p.read_text(encoding="utf-8"))
            os.replace(p, p.with_name(p.name + ".bak"))
        except ValueError:
            pass
    os.replace(tmp, p)


def entero(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def mediana(xs, defecto=0.0):
    xs = [x for x in xs if x is not None]
    return st.median(xs) if xs else defecto


def llano(s):
    s = unicodedata.normalize("NFD", unicodedata.normalize("NFC", (s or "").lower()).replace("ñ", "\0"))
    return "".join(c for c in s if not unicodedata.combining(c)).replace("\0", "ñ")


VACIAS = set("""a al ante asi con cuando de del desde e el ella en entre era es esa ese eso esta este esto fue ha hasta hay la
las le les lo los mas me mi mis muy ni no nos o para pero por porque que quien se si sin sobre solo son su sus te tu un una uno
y ya yo roblox shorts short historia historias parte viral fyp animacion humor""".split())


def palabras(s, todas=False):
    k = re.findall(r"[a-z0-9ñ]+", llano(re.sub(r"#\w+", " ", s or "")))
    return k if todas else [w for w in k if w not in VACIAS]


FORMATOS = {"A": "Crush imposible", "B": "Familia exagerada", "C": "Escuela absurda",
            "D": "Regla loca o dinero", "E": "Pueblo con una regla", "F": "La maestra dice un disparate", "O": "Otro"}
_REGLAS = (("E", r"\b(en )?(este|un|mi) (pueblo|mundo|planeta|ciudad)\b|\btodos nacemos\b"),
           ("F", r"\bmaestra dijo que (?!no (podiamos|se|puedo|sabia)\b)"),
           ("A", r"\bcrush\b"),
           ("C", r"\bmaestr|\bprofe|\bescuela|\bexamen|\bsalon\b|\bclase\b|\bdirector|\balumn|\btarea\b|\brecreo\b|\bcolegio|"
                 r"\blapic|\bmate\w*tica|\breprob"),
           ("D", r"\bdolares?\b|\bmillon|\bpagan?\b|\bgano\b|\bcobra|\bultimo (en|que)\b|\breto\b|\bdinero\b|\bapuesta|\bpesos\b"),
           ("B", r"\bmama\b|\bpapa\b|\bherman|\babuel|\bfamilia\b|\bprim[oa]\b|\bpadres?\b|\bmadre\b|\btia\b|\btio\b|\bniñera\b|\bcasa\b"),
           ("A", r"\bnovi[oa]s?\b|\bme gusta (un|una|el|la)\b"))


def formato(titulo):
    t = llano(re.sub(r"#\w+", " ", titulo or ""))
    return next((f for f, r in _REGLAS if re.search(r, t)), "O")


_MECANISMOS = (("pago_por_accion", r"\bpor cada\b|\bcada vez que\b|\bme pagan\b|\bte pagan\b|\bcuesta\b|\bcobra\b|\bpierdes?\b.*dolares"),
               ("prohibido", r"\bprohib|\bnadie puede\b|\bsolo pued|\bsolo pod|\bno se puede\b"),
               ("todos_menos_yo", r"\bexcepto yo\b|\bmenos yo\b|\bfing"),
               ("al_pie_de_la_letra", r"\bdijo\b|\bhice caso\b|\bme dijo\b"),
               ("espera_eterna", r"\baños\b|\bdias\b.*\besper|\besper"),
               ("obstaculo_crush", r"\bcrush\b"),
               ("rol_cambiado", r"\bnuev[oa]\b|\bes mi\b|\bahora es\b|\bser[ií]a\b"),
               ("ultimo_en_irse", r"\bultimo\b|\bnadie sale\b"),
               ("abandono", r"\bdejo\b|\bolvid|\bsin mi\b|\bse fue\b"))


def mecanismo(titulo):
    t = llano(titulo)
    return next((m for m, r in _MECANISMOS if re.search(r, t)), "otro")


# Los ingredientes de una historia. Un título puede tener varios: «En este pueblo te pagan por...» es pueblo + dinero.
INGREDIENTES = {
    "pueblo": ("Un pueblo con una regla", r"\b(en )?(este|un|mi|nuestro) (pueblo|mundo|planeta|ciudad)\b|\btodos nacemos\b"),
    "dinero": ("Plata por hacer algo", r"\bdolar(es)?\b|\bmillon(ario|aria)?\b(?! de (personas|nosotros))|\bpagan?\b|\$|\bcuestan?\b|\bprecio\b|\bpesos\b|\bdinero\b|\bcobra"),
    "prohibido": ("Algo prohibido", r"\bprohib|\bnadie puede\b|\bsolo pued|\bsolo pod|\bno (se )?pued"),
    "crush": ("El crush", r"\bcrush\b|\bnovi[oa]s?\b|\bte gusta\b|\bme gusta\b|\benamor|\bbesos?\b"),
    "maestra": ("La maestra o la escuela", r"\bmaestr|\bprofe|\bescuela|\bexamen|\bsalon\b|\bclase\b|\bdirector|\bcolegio"),
    "familia": ("La familia", r"\bmama|\bpapa\b|\bherman|\babuel|\bsuegr|\bniñera\b"),
    "dijo": ("Una frase tomada al pie de la letra", r"\bdijo\b|\bhice caso\b"),
    "menos_yo": ("Todos menos yo", r"\b(menos|excepto) (yo|a mi)\b|\bsoy (el|la) unic[oa]\b"),
    "fingir": ("Todos fingen", r"\bfing"),
    "ultimo": ("El último que se vaya gana", r"\bultimo\b|\bnadie sale\b"),
    "espera": ("Una espera eterna", r"\baños\b|\bcada semana\b|\btodos los dias\b|\besper"),
    "cambio": ("Alguien se transforma", r"\bconvier|\bconvert|\bdespert|\bdespiert|\bamanec"),
    "miedo": ("Un monstruo o algo raro", r"\bmonstruo|\bfantasma|\bdesaparec|\bmiedo\b"),
    "amigo": ("El mejor amigo", r"\bmejor amig"),
}


def ingredientes(titulo):
    t = llano(re.sub(r"#\w+", " ", titulo or ""))
    return [k for k, (_, r) in INGREDIENTES.items() if re.search(r, t)]


BANDAS = ((0, 60, "menos de 60 s"), (60, 90, "60 a 90 s"), (90, 110, "90 a 110 s"),
          (110, 125, "110 a 125 s"), (125, 181, "más de 125 s"))


def banda(seg):
    return next((n for a, b, n in BANDAS if a <= (seg or 0) < b), None)


# Las vistas de los Shorts del nicho no se reparten parejo: hay un bulto en unas 30 mil, un valle en unas 140 mil y otro bulto arriba del millón.
def etapa(vistas, momento="frenado"):
    if vistas >= 300000:
        return "explotó"
    if vistas >= 100000:
        return "cruzando"
    if momento != "frenado":
        return "en prueba"
    return "tope de la prueba" if vistas >= 15000 else "no pasó la prueba"


def log2(x):
    return math.log(max(x, 1e-9), 2)


def parecido(a, b, idf=None):
    """0 a 1: cuánto comparten dos títulos, dando más peso a las palabras raras."""
    a, b = set(palabras(a)), set(palabras(b))
    if not a or not b:
        return 0.0
    p = (lambda w: idf.get(w, idf.get("*", 8.0))) if idf else (lambda w: 1.0)
    return sum(map(p, a & b)) / sum(map(p, a | b))
