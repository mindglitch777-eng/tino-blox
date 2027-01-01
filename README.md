# Tino Blox: los robots del canal

Varias veces por día GitHub enciende nueve programas en orden. Si uno falla, los demás siguen con el último dato bueno.

| Robot | Archivo | Qué hace |
|---|---|---|
| Medidor | `robots/medir.py` | Vistas propias en cada corrida, nicho una vez por día. API de YouTube si hay clave; si no, RSS público |
| Radar | `robots/radar.py` | Videos que superan 3 veces lo normal de su canal, corregido por edad |
| Olero | `robots/olas.py` | Qué ingredientes entran y salen en el nicho y cuáles hacen explotar a los canales chicos. Se toma examen y de ahí sale su peso |
| Aprendiz | `robots/aprender.py` | Mezcla el nicho con nuestros resultados y pone a prueba su propio predictor |
| Ideólogo | `robots/ideas.py` | Puntúa premisas, descarta repetidas y arma los 21 videos de la semana |
| Guionista | `robots/guion.py` | Tres estructuras (escalada, pueblo, reloj) de 33 escenas, con segundos, palabras, función y la pregunta que queda abierta |
| Inspector | `robots/control.py` | `python -m robots.control guion.txt otros*.txt` revisa un guion antes de animarlo |
| Vigía | `robots/vigia.py` | Alertas: datos viejos, días sin videos, vistas que bajan, falta de premisas |
| Cartelero | `robots/panel.py` | Junta todo en `datos/estado.json`, que lee la página |

Claude escribe las frases y hace el video. No hay guiones de plantilla porque YouTube no los monetiza.

- **Encender a mano:** pestaña Actions, "Robots de Tino Blox", Run workflow.
- **Clave opcional:** secreto `YT_API_KEY`. Suma suscriptores, comentarios, duraciones y búsqueda de canales nuevos.
- **Premisas:** `datos/semillas.json`; las nuevas van en `datos/semillas_extra.json` con `formato`, `titulo`, `escala` (tres pasos separados por comas) y `pista`.
- **Encargos:** `datos/ideas.json`, campo `encargos`: mezclas que funcionan y de las que faltan premisas.
- **Retención:** `python -m robots.retencion datos.json` carga lo que muestra YouTube Studio; el aprendiz lo usa.
- **Plan:** `datos/ideas.json` y `datos/partituras.json`. Queda fijo el viernes hasta las 9:00 y después pasa a la semana siguiente.
- **Pruebas:** `python -m pytest -q -n auto`. Rompen a propósito fuentes, archivos y robots.
- Un mail de GitHub avisa solo si un robot falla tres corridas seguidas.
