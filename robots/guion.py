"""Robot 6, guionista. Convierte cada premisa en una partitura con una de tres estructuras: 33 escenas con tiempo, función y largo exactos.

El texto final lo escribe Claude al crear el video, a propósito: YouTube no monetiza guiones de plantilla, así que acá se
fija la estructura que funciona y se deja libre lo que tiene que ser único. `control.py` revisa después el resultado.
"""
from .comun import ahora, guardar, leer, mediana

# función, escenas, qué tiene que pasar, qué se pregunta el que mira (mientras haya una pregunta abierta, se queda)
GANCHO = ("Gancho", 1, "La primera frase cuenta el problema entero, con las palabras del título, y se ve en pantalla. Máximo 14 palabras, sin presentación. "
          "Escribir tres versiones y quedarse con la que haga preguntar «¿y cómo?».", "¿Cómo puede ser?")
CIERRE = ("Cierre", 1, "«Suscríbete» metido en el chiste. Cortar ahí, sin despedida: la última imagen se parece a la primera para que vuelva a empezar.", "")
ESTRUCTURAS = {
    "escalada": (GANCHO,
        ("Regla", 2, "Cómo empezó y qué dijo exactamente el adulto o el contrato. Esa frase vuelve al final.", "¿Qué va a hacer Tino?"),
        ("Pista", 1, "Mostrar al pasar, como un chiste: {pista}. No explicar que importa.", "¿Hasta dónde llega esto?"),
        ("Primera vuelta", 3, "La versión más chica y creíble del problema. Termina con un remate de 4 palabras o menos, antes del segundo 15.", "¿Le va a salir?"),
        ("Segunda vuelta", 4, "Sube el absurdo: {e0}. Entra un segundo personaje que se lo toma en serio.", "¿Quién lo frena?"),
        ("Tercera vuelta", 4, "Sube otra vez: {e1}. Un número concreto y ridículo.", "¿Puede ser peor?"),
        ("Se va de las manos", 4, "Ya se enteró todo el mundo: {e2}. Repetir el estribillo con un cambio.", "¿Cómo sale de esta?"),
        ("Todo perdido", 3, "Tino pierde lo que más quería. Un segundo de calma y una frase sincera, sin chiste.", "¿Se rinde?"),
        ("Se acuerda", 2, "Vuelve la pista: {pista}.", "¿Para qué servía?"),
        ("Contraataque", 4, "Usa la pista contra la regla. Ritmo más rápido, frases de 3 o 4 palabras.", "¿Funciona?"),
        ("El adulto se rompe", 3, "Le devuelven su propia frase, palabra por palabra.", "¿Qué va a decir?"),
        ("Remate", 1, "Un último giro que cambia lo que se creía. Tiene que sorprender aunque ya se haya ganado.", "¿Entonces siempre fue así?"), CIERRE),
    "pueblo": (GANCHO,
        ("La regla en acción", 3, "No explicarla: mostrar a tres vecinos viviendo con ella, uno por escena.", "¿Qué pasa si alguien no la cumple?"),
        ("El castigo", 1, "Uno la rompe y se ve la consecuencia. Corto y gracioso.", "¿Y a Tino le va a pasar?"),
        ("Lo que le duele a Tino", 2, "Por qué esta regla es peor para él que para nadie. Acá está el corazón de la historia.", "¿Cómo va a vivir así?"),
        ("Pista", 1, "Mostrar al pasar: {pista}.", "¿Encuentra un truco?"),
        ("Primer truco", 4, "Intenta esquivarla: {e0}. Casi le sale.", "¿Lo van a descubrir?"),
        ("Todos lo copian", 4, "El truco se hace famoso: {e1}. Un número concreto y ridículo.", "¿Qué puede salir mal?"),
        ("El pueblo explota", 4, "La regla se vuelve contra todos: {e2}.", "¿Quién inventó esto?"),
        ("Le toca elegir", 3, "Cumplir la regla o salvar a alguien. Un segundo de silencio.", "¿Qué elige?"),
        ("La rompe", 4, "La rompe delante de todos usando la pista: {pista}.", "¿Lo castigan?"),
        ("La verdad", 3, "Por qué existía la regla. Tiene que ser simple, tierno o ridículo.", "¿Y ahora?"),
        ("Regla nueva", 2, "Ponen otra regla, y es peor. Tino mira a cámara.", "¿Cuál será la próxima?"), CIERRE),
    "reloj": (GANCHO,
        ("Empieza la cuenta", 2, "Qué se gana, qué se pierde y cuánto falta. El número queda en pantalla y no para.", "¿Llega?"),
        ("Pista", 1, "Mostrar al pasar: {pista}.", "¿Por qué mostraron eso?"),
        ("Parece fácil", 3, "Arranca ganando. Un remate corto antes del segundo 15.", "¿Dónde está la trampa?"),
        ("La trampa", 4, "La letra chica: {e0}.", "¿Abandona?"),
        ("Un rival", 4, "Alguien quiere que pierda: {e1}. Casi pierde en el último instante.", "¿Quién gana?"),
        ("Lo que cuesta", 4, "Para seguir tiene que dejar algo que quiere: {e2}.", "¿Vale la pena?"),
        ("Queda solo", 3, "Nadie lo acompaña. Una frase sincera, sin chiste.", "¿Para qué seguir?"),
        ("Último minuto", 5, "Planos cortos, frases de 3 o 4 palabras, el número baja.", "¿Llega o no?"),
        ("La jugada", 3, "Usa la pista: {pista}. Gana de una forma que nadie esperaba.", "¿Eso se puede?"),
        ("El precio", 2, "Le devuelven la frase del principio con otro sentido.", "¿Y el premio?"), CIERRE),
}
POR_FORMATO = {"A": ("escalada", "reloj"), "B": ("escalada", "reloj"), "C": ("escalada", "pueblo"), "D": ("reloj", "escalada"), "E": ("pueblo", "reloj"), "F": ("escalada", "pueblo")}
ESCENAS = 33
# Lo medido en el nicho para cada formato. Son pistas con pocas muestras, no leyes.
NOTAS = {"D": ("La plata se gana con una acción que se vea: pisar, subir, cargar. Con cosas invisibles, como decir la verdad, rindió poco.",),
         "E": ("El pueblo solo ya no alcanza: sumarle un segundo ingrediente, como una prohibición, plata o el crush.",),
         "F": ("La maestra afirma un disparate con total seguridad y nunca duda. Toda la clase empieza a vivir como si fuera cierto.",
               "El final tiene que darle la razón de una forma que nadie esperaba.")}


def partitura(idea, seg=105, ritmo=200, estructura=None):
    """Reparte los segundos entre las escenas y devuelve la ficha completa del video."""
    estructura = estructura or POR_FORMATO.get(idea["formato"], ("escalada",))[0]
    partes = ESTRUCTURAS[estructura]
    e = [x.strip() for x in idea["escala"].replace(";", ",").split(",")]
    e = (e + ["una versión todavía más grande"] * 3)[:3] if len(e) < 3 else [e[0], e[1], ", ".join(e[2:])]
    total, t, k, filas = round(seg * ritmo / 60), 0.0, 1, []
    for nombre, n, que, abierta in partes:
        dura = seg * n / ESCENAS
        filas.append({"parte": nombre, "escenas": f"{k}" if n == 1 else f"{k} a {k + n - 1}", "desde": round(t, 1), "hasta": round(t + dura, 1),
                      "palabras": round(total * n / ESCENAS), "que": que.format(pista=idea["pista"], e0=e[0], e1=e[1], e2=e[2]), "abierta": abierta})
        t, k = t + dura, k + n
    return {"titulo": idea["titulo"], "formato": idea["formato"], "sale": idea.get("sale"), "estructura": estructura, "segundos": seg, "palabras": total,
            "escenas": ESCENAS, "partes": filas, "notas": list(NOTAS.get(idea["formato"], ())),
            "estribillo": "una frase de 2 a 4 palabras que vuelve 3 veces, cada vez con otro sentido",
            "prohibido": ["nombrar Roblox o marcas", "despedida o saludo", "explicar el chiste", "dos escenas seguidas en el mismo plano",
                          "contar algo antes del problema", "más de 10 segundos sin que cambie la situación"]}


def repartir_estructuras(plan):
    """Cada formato alterna sus dos estructuras y nunca salen tres seguidas iguales: dos historias parecidas aburren y YouTube las castiga."""
    sal, usos = [], {}
    for x in plan:
        op = POR_FORMATO.get(x["formato"], ("escalada",))
        n = usos.get(x["formato"], 0)
        usos[x["formato"]] = n + 1
        o = [op[n % len(op)], op[(n + 1) % len(op)]]
        sal.append(o[1] if sal[-2:] == [o[0]] * 2 else o[0])
    return sal


def duracion_ideal(a):
    """La banda que mejor rinde según el nicho y nosotros, siempre dentro de 95 a 118 segundos."""
    d = a.get("duraciones", {})
    ef = {k: d.get(k, {}).get("efecto", 0) for k in ("90 a 110 s", "110 a 125 s")}
    dif = ef["110 a 125 s"] - ef["90 a 110 s"]
    return round(max(95, min(118, 106 + 12 * dif)))


def correr():
    i, a = leer("ideas.json", {"plan": []}), leer("aprendizaje.json", {})
    seg = duracion_ideal(a)
    ps = [partitura(x, seg, estructura=e) for x, e in zip(i["plan"], repartir_estructuras(i["plan"]))]
    guardar("partituras.json", {"hecho": ahora().isoformat(timespec="minutes"), "segundos": seg, "partituras": ps})
    return f"{len(ps)} partituras de {seg} segundos, unas {int(mediana([p['palabras'] for p in ps]))} palabras cada una", []
