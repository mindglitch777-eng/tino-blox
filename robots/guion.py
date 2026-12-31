"""Robot 5, guionista. Convierte cada premisa en una partitura: 33 escenas con tiempo, función y largo exactos.

El texto final lo escribe Claude al crear el video, a propósito: YouTube no monetiza guiones de plantilla, así que acá se
fija la estructura que funciona y se deja libre lo que tiene que ser único. `control.py` revisa después el resultado.
"""
from .comun import ahora, guardar, leer, mediana

# función, escenas, qué tiene que pasar
ESTRUCTURA = (
    ("Gancho", 1, "La primera frase cuenta el problema entero, con las palabras del título, y se ve en pantalla. Máximo 15 palabras."),
    ("Regla", 2, "Cómo empezó y qué dijo exactamente el adulto o el contrato. Esa frase vuelve al final."),
    ("Pista", 1, "Mostrar al pasar, como un chiste: {pista}. No explicar que importa."),
    ("Primera vuelta", 3, "La versión más chica y creíble del problema. Termina con un remate de 4 palabras o menos."),
    ("Segunda vuelta", 4, "Sube el absurdo: {e0}. Entra un segundo personaje que se lo toma en serio."),
    ("Tercera vuelta", 4, "Sube otra vez: {e1}. Un número concreto y ridículo."),
    ("Se va de las manos", 4, "Ya se enteró todo el mundo: {e2}. Repetir el estribillo con un cambio."),
    ("Todo perdido", 3, "Tino pierde lo que más quería. Un segundo de calma y una frase sincera, sin chiste."),
    ("Se acuerda", 2, "Vuelve la pista: {pista}."),
    ("Contraataque", 4, "Usa la pista contra la regla. Ritmo más rápido, frases de 3 o 4 palabras."),
    ("El adulto se rompe", 3, "Le devuelven su propia frase, palabra por palabra."),
    ("Remate", 1, "Un último giro que cambia lo que se creía. Tiene que sorprender aunque ya se haya ganado."),
    ("Cierre", 1, "«Suscríbete» metido en el chiste. Cortar ahí, sin despedida."),
)
ESCENAS = sum(n for _, n, _ in ESTRUCTURA)


def partitura(idea, seg=105, ritmo=200):
    """Reparte los segundos entre las escenas y devuelve la ficha completa del video."""
    e = [x.strip() for x in idea["escala"].replace(";", ",").split(",")]
    e = (e + ["una versión todavía más grande"] * 3)[:3] if len(e) < 3 else [e[0], e[1], ", ".join(e[2:])]
    total, t, k, filas = round(seg * ritmo / 60), 0.0, 1, []
    for nombre, n, que in ESTRUCTURA:
        dura = seg * n / ESCENAS
        filas.append({"parte": nombre, "escenas": f"{k}" if n == 1 else f"{k} a {k + n - 1}", "desde": round(t, 1), "hasta": round(t + dura, 1),
                      "palabras": round(total * n / ESCENAS), "que": que.format(pista=idea["pista"], e0=e[0], e1=e[1], e2=e[2])})
        t, k = t + dura, k + n
    return {"titulo": idea["titulo"], "formato": idea["formato"], "sale": idea.get("sale"), "segundos": seg, "palabras": total,
            "escenas": ESCENAS, "partes": filas,
            "estribillo": "una frase de 2 a 4 palabras que vuelve 3 veces, cada vez con otro sentido",
            "prohibido": ["nombrar Roblox o marcas", "despedida o saludo", "explicar el chiste", "dos escenas seguidas en el mismo plano"]}


def duracion_ideal(a):
    """La banda que mejor rinde según el nicho y nosotros, siempre dentro de 95 a 118 segundos."""
    d = a.get("duraciones", {})
    ef = {k: d.get(k, {}).get("efecto", 0) for k in ("90 a 110 s", "110 a 125 s")}
    dif = ef["110 a 125 s"] - ef["90 a 110 s"]
    return round(max(95, min(118, 106 + 12 * dif)))


def correr():
    i, a = leer("ideas.json", {"plan": []}), leer("aprendizaje.json", {})
    seg = duracion_ideal(a)
    ps = [partitura(x, seg) for x in i["plan"]]
    guardar("partituras.json", {"hecho": ahora().isoformat(timespec="minutes"), "segundos": seg, "partituras": ps})
    return f"{len(ps)} partituras de {seg} segundos, unas {int(mediana([p['palabras'] for p in ps]))} palabras cada una", []
