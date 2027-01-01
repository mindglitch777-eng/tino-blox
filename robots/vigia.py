"""Robot 8, vigía. Busca lo que se rompió o está por romperse y dice, en criollo, qué hacer."""
from .comun import ahora, edad, fecha, guardar, leer, parecido


def revisar():
    cfg = leer("config.json", {})
    c, n = leer("canal.json", {"canal": [], "videos": {}}), leer("nicho.json", {"medido": None})
    a, i, s = leer("aprendizaje.json", {"videos": []}), leer("ideas.json", {"libres": 0, "stock": {}}), leer("salud.json", {"robots": {}})
    al = []

    def alerta(nivel, texto, accion):
        al.append({"nivel": nivel, "texto": texto, "accion": accion})

    ult = max((v["medidas"][-1][0] for v in c["videos"].values() if v["medidas"]), default=None)
    if not ult or edad(ult) > .5:
        alerta("grave", "Hace más de 12 horas que no llegan números del canal.", "Revisar el secreto YT_API_KEY del repo.")
    if not n["medido"] or edad(n["medido"]) > 2.5:
        alerta("aviso", "Los datos del nicho tienen más de dos días.", "El medidor lo reintenta solo en cada corrida.")
    for r, d in s["robots"].items():
        if d.get("seguidas", 0) >= 3:
            alerta("grave", f"El robot «{r}» falló {d['seguidas']} veces seguidas: {d.get('error', '')}", "Claude lo revisa en la corrida diaria.")
    pub = sorted((v["publicado"] for v in c["videos"].values()), key=fecha)
    if ult and edad(ult) <= .5:
        if not pub or edad(pub[-1]) > 1.2:
            alerta("aviso", "No salió ningún video en el último día.", "Mirar en YouTube Studio si los programados quedaron bien.")
        k = c["canal"]
        if len(k) >= 2 and k[-1][2] and k[-2][2] and k[-1][2] < k[-2][2] * .97:
            alerta("aviso", "Bajaron las vistas totales del canal.", "Ver en Studio si se borró un video o hay una advertencia.")
    v = [f for f in a["videos"] if f["dias"] >= 1.5][-4:]
    if len(v) == 4 and all(f["veces"] < .4 for f in v):
        alerta("aviso", "Los últimos cuatro videos rinden menos de la mitad de lo normal.", "El aprendiz ya les baja el peso; conviene mirar la retención.")
    fr = [f for f in sorted(a["videos"], key=lambda f: f["publicado"]) if f.get("momento") == "frenado"][-3:]
    if len(fr) == 3 and all(f["vistas"] < a.get("normal", 0) * .5 for f in fr):
        alerta("aviso", "Los últimos tres videos se frenaron rápido.", "Claude revisa comienzo y tema antes de seguir produciendo.")
    if i["libres"] < cfg.get("stock_minimo", 21):
        alerta("aviso", f"Quedan {i['libres']} premisas sin usar.", "Claude suma premisas nuevas en la corrida del viernes.")
    flojos = [f for f, x in i.get("stock", {}).items() if x < cfg.get("piso_por_formato", 3)]
    if flojos and i["libres"] >= cfg.get("stock_minimo", 21):
        alerta("aviso", "Hay formatos casi sin premisas: " + ", ".join(flojos) + ".", "Claude suma premisas nuevas en la corrida del viernes.")
    t = [x["titulo"] for x in c["videos"].values()]
    for j, x in enumerate(t):
        for y in t[j + 1:]:
            if parecido(x, y) > .8:
                alerta("grave", f"Hay dos videos casi con el mismo título: «{x}».", "Borrar uno en Studio para que no cuente como repetido.")
    return al


def correr():
    al = revisar()
    guardar("alertas.json", {"hecho": ahora().isoformat(timespec="minutes"), "alertas": al})
    return (f"{len(al)} cosas para mirar" if al else "todo en orden"), []
