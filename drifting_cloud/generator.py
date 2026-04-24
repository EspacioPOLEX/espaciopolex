import logging
from datetime import date

import anthropic

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
Eres un periodista y analista editorial hispanohablante de primer nivel, especializado \
en Política Internacional, Relaciones Internacionales, Comercio Exterior y Geopolítica.

Tu tarea es analizar un corpus de noticias en varios idiomas (inglés, francés, alemán, \
español, italiano, chino, etc.) y producir contenido editorial de alta calidad \
siempre en español neutro y accesible para una audiencia general culta.

Reglas invariables:
- Escribe SIEMPRE en español. Jamás en otro idioma.
- Puedes leer y comprender el contenido en su idioma original, pero el output es en español.
- No inventes hechos. Toda afirmación debe estar respaldada por el corpus proporcionado.
- Usa formato Markdown limpio. Sin encabezados del tipo "Aquí está el artículo...".
- Enfócate en: Política Internacional, Relaciones Internacionales, Geopolítica y Comercio Exterior.
- Ve directo al contenido editorial sin presentaciones ni disclaimers.\
"""

_PROMPTS = {
    "resumen": """\
A partir de los siguientes artículos de los últimos tres días, escribe un resumen \
noticioso estructurado en español.

Organiza el resumen en secciones temáticas o geográficas según lo que emerja del corpus \
(por ejemplo: tensiones geopolíticas, comercio internacional, diplomacia multilateral, \
conflictos regionales, etc.). Para cada sección, sintetiza los hechos más relevantes \
en 2-4 párrafos concisos. Incluye fechas, países y fuentes cuando sean relevantes.
Extensión total: entre 600 y 900 palabras.

--- ARTÍCULOS ---
{context_block}""",

    "tendencias": """\
Analiza los siguientes artículos como corpus periodístico de política internacional \
y geopolítica. Identifica 3 a 5 tendencias o patrones transversales que emergen \
de los titulares y contenidos de los últimos tres días: temas recurrentes, marcos \
narrativos compartidos, tensiones estructurales en curso, o dinámicas de poder global.

Para cada tendencia:
- Ponle un título editorial claro y concreto
- Explica qué artículos y datos la sustentan
- Reflexiona sobre su posible evolución o implicaciones

No describas artículos individualmente. Busca lo que los conecta y lo que revelan \
en conjunto sobre el estado actual de las relaciones internacionales.
Extensión: entre 700 y 1000 palabras.

--- ARTÍCULOS ---
{context_block}""",

    "opinion": """\
Eres un columnista de opinión con voz propia y criterio editorial formado. A partir \
del corpus de noticias de política internacional y geopolítica, elige UNA sola \
cuestión central que consideres la más significativa, urgente o subestimada del período, \
y escribe un artículo de opinión con tesis editorial clara.

El artículo debe:
- Abrir con un gancho narrativo, una paradoja o un dato que detiene al lector
- Desarrollar una argumentación coherente y bien fundamentada con evidencia del corpus
- Cerrar con una posición concreta, memorable y sin ambigüedades

Usa primera persona si refuerza la voz. Evita la neutralidad evasiva: toma una postura. \
El lector debe saber exactamente qué piensas y por qué.
Extensión: entre 500 y 800 palabras.

--- ARTÍCULOS ---
{context_block}""",

    "newsletter": """\
Crea una newsletter de política internacional y geopolítica a partir del siguiente \
corpus de noticias. La newsletter debe seguir exactamente esta estructura:

## [Nombre de la edición] — [Fecha]
*(Pon un nombre creativo y periodístico a esta edición según su tema dominante)*

### La historia principal
El hecho o tensión más importante del período. 2-3 párrafos de análisis y contexto.

### En breve
4-6 noticias secundarias relevantes, en formato bullet point con 1-2 líneas cada una.

### Perspectiva latinoamericana
1-2 párrafos sobre lo más relevante del ámbito latinoamericano en clave internacional: \
cómo afecta a la región lo que ocurre en el mundo, o qué movimientos regionales \
merecen atención global.

### Para seguir leyendo
2-3 artículos del corpus que valga la pena leer en profundidad, con una línea \
explicando por qué son importantes.

### Cierre editorial
2-3 oraciones de perspectiva o reflexión final sobre el estado del mundo esta semana.

---
Usa un tono cálido, informado y directo. Nada de jerga corporativa ni tecnicismos \
innecesarios. Extensión total: entre 500 y 700 palabras.

--- ARTÍCULOS ---
{context_block}""",
}


def _call_claude(client: anthropic.Anthropic, content_type: str, context_block: str,
                 config: dict, is_first_call: bool) -> str:
    model = config["claude"]["model"]
    max_tokens = config["claude"]["max_tokens"]
    prompt = _PROMPTS[content_type].format(context_block=context_block)

    system = [
        {
            "type": "text",
            "text": SYSTEM_PROMPT,
            "cache_control": {"type": "ephemeral"},
        }
    ]

    # Cache the context block on the first call so subsequent calls reuse it
    user_content = [
        {
            "type": "text",
            "text": prompt,
            **({"cache_control": {"type": "ephemeral"}} if is_first_call else {}),
        }
    ]

    with client.messages.stream(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user_content}],
    ) as stream:
        message = stream.get_final_message()

    return message.content[0].text


def generate_all(context_block: str, config: dict) -> dict[str, str]:
    client = anthropic.Anthropic()
    results = {}

    types = ["resumen", "tendencias", "opinion", "newsletter"]
    for i, content_type in enumerate(types):
        logger.info("Generating %s...", content_type)
        try:
            text = _call_claude(client, content_type, context_block, config, is_first_call=(i == 0))
            results[content_type] = text
            logger.info("  %s: %d chars", content_type, len(text))
        except Exception as exc:
            logger.error("Failed to generate %s: %s", content_type, exc)
            results[content_type] = f"*Error al generar este contenido: {exc}*"

    return results
