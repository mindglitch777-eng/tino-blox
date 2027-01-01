"""Robot 9, cartelero. Junta todo en estado.json, que es lo único que lee la página del mapa."""
from .comun import CANAL, ahora, etapa, formato, guardar, ingredientes, leer


def correr():
    c, r, a = leer("canal.json", {"canal": [], "videos": {}}), leer("radar.json", {}), leer("aprendizaje.json", {})
    i, p, al, n = leer("ideas.json", {}), leer("partituras.json", {}), leer("alertas.json", {"alertas": []}), leer("nicho.json", {"canales": {}, "videos": {}})
    o, ret = leer("olas.json", {}), leer("retencion.json", {"medido": None, "videos": {}})
    por_id = {f["id"]: f for f in a.get("videos", [])}
    videos = [{"id": k, "titulo": v["titulo"], "publicado": v["publicado"], "dura": v["dura"], "vistas": v["medidas"][-1][1],
               "likes": v["medidas"][-1][2], "comentarios": v["medidas"][-1][3], "veces": por_id.get(k, {}).get("veces"),
               "formato": formato(v["titulo"]), "momento": por_id.get(k, {}).get("momento", "midiendo"), "impulso": por_id.get(k, {}).get("impulso"),
               "etapa": etapa(v["medidas"][-1][1], por_id.get(k, {}).get("momento", "midiendo")),
               "ingredientes": ingredientes(v["titulo"]), "retencion": ret["videos"].get(k), "serie": [[m[0], m[1]] for m in v["medidas"]][-40:]}
              for k, v in c["videos"].items() if v["medidas"]]
    dias = {x[0][:10]: x for x in c["canal"]}                # la última medida de cada día
    guardar("estado.json", {
        "hecho": ahora().isoformat(timespec="minutes"), "canal_id": CANAL, "robots": leer("salud.json", {"robots": {}})["robots"],
        "pruebas": leer("pruebas.json"), "canal": list(dias.values())[-90:],
        "videos": sorted(videos, key=lambda v: v["publicado"], reverse=True),
        "reparto": r.get("reparto", []), "nicho": {"medido": n.get("medido"), "canales": len(n["canales"]), "videos": len(n["videos"])},
        "formatos": r.get("formatos", {}), "outliers": r.get("outliers", [])[:12],
        "aprendizaje": {k: a.get(k) for k in ("formatos", "duraciones", "horas", "examen", "acierto_propio", "confianza", "lecciones", "normal", "diagnostico")},
        "ideas": {k: i.get(k) for k in ("libres", "stock", "cupo", "semana", "encargos", "banco")} | {"descartadas": len(i.get("descartadas", []))},
        "plan": i.get("plan", []), "olas": {k: o.get(k) for k in ("olas", "mezclas", "frases", "azar_chicos", "examen", "peso")}, "retencion_de": ret["medido"],
        "partitura": (p.get("partituras") or [None])[0], "alertas": al["alertas"]})
    return "página actualizada", []
