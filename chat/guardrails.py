import json
import math
import re
import unicodedata
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
CATALOGO_PATH = BASE_DIR / "chat" / "catalogo.json"

DEFAULT_CHIPS = [
    "Ver sabores",
    "Puntos aliados",
    "Caja a domicilio",
    "Hablar con un asesor",
]


def load_catalogo() -> dict[str, Any]:
    with CATALOGO_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def normalize_text(text: str) -> str:
    text = text.lower().strip()
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = re.sub(r"\s+", " ", text)
    return text


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def nearest_allies(lat: float, lng: float, catalogo: dict[str, Any], count: int = 2) -> list[dict[str, Any]]:
    aliados = catalogo.get("aliados", [])
    ranked = sorted(
        aliados,
        key=lambda a: haversine_km(lat, lng, float(a["lat"]), float(a["lng"])),
    )
    return ranked[:count]


def format_ally_short(ally: dict[str, Any]) -> str:
    return f"{ally['nombreCorto']} ({ally['zona']})"


def build_no_ally_reply(ally1: str, ally2: str) -> str:
    return (
        f"Aún no tenemos aliado en ese sector, pero los más cercanos son "
        f"{ally1} y {ally2}, o podemos enviarte una caja a domicilio."
    )


def find_matching_ally(norm_msg: str, catalogo: dict[str, Any]) -> dict[str, Any] | None:
    for ally in catalogo.get("aliados", []):
        candidates = [ally["nombre"], ally["nombreCorto"], ally["zona"], *ally.get("aliases", [])]
        for cand in candidates:
            nc = normalize_text(cand)
            if nc and re.search(rf"\b{re.escape(nc)}\b", norm_msg):
                return ally
    return None


def find_matching_unserved_place(norm_msg: str, catalogo: dict[str, Any]) -> dict[str, Any] | None:
    for place in catalogo.get("lugaresSinAliado", []):
        candidates = [place["nombre"], *place.get("aliases", [])]
        for cand in candidates:
            nc = normalize_text(cand)
            if nc and re.search(rf"\b{re.escape(nc)}\b", norm_msg):
                return place
    return None


def looks_like_location_query(norm_msg: str) -> bool:
    patterns = [
        r"\ben\s+[a-z0-9\s]{3,}",
        r"\b(sector|barrio|localidad|zona|ciudad|municipio|punto|puntos|ubicacion|ubicaciones|donde|aliado|aliados|cerca)\b",
    ]
    return any(re.search(p, norm_msg) for p in patterns)


def enforce_max_three_lines(text: str) -> str:
    """Guardrail 2: Máximo 3 líneas de texto por mensaje."""
    raw_lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n") if line.strip()]
    if not raw_lines:
        return "Cuéntame si buscas sabores, puntos aliados o caja a domicilio."

    if len(raw_lines) > 3:
        raw_lines = raw_lines[:3]

    # Ensure each line is concise and total length stays compact for mobile
    cleaned_lines: list[str] = []
    for line in raw_lines:
        line = line.replace("**", "")
        line = re.sub(r"\s+", " ", line).strip()
        if len(line) > 220:
            cut = line[:217].rsplit(" ", 1)[0].rstrip(",;:")
            line = cut + "..."
        cleaned_lines.append(line)

    return "\n".join(cleaned_lines[:3])


def detect_out_of_catalog_intent(norm_msg: str) -> str | None:
    if re.search(r"\b(precio|precios|cuesta|cuestan|vale|valen|valor|cuanto|costo|costos|promocion|descuento)\b", norm_msg):
        return "precios"
    if re.search(r"\b(horario|horarios|hora|horas|abren|cierran|abierto|cerrado|atienden)\b", norm_msg):
        return "horarios"
    if re.search(r"\b(ingrediente|ingredientes|azucar|calorias|vegano|vegana|sin gluten|alergia|lactosa|leche)\b", norm_msg):
        return "ingredientes"
    if re.search(r"\b(reclamo|queja|problema|mal estado|pedido|evento|eventos|mayor|empresarial|asesor|humano|persona|whatsapp)\b", norm_msg):
        return "asesor"
    return None


def is_reply_grounded(reply: str, catalogo: dict[str, Any]) -> bool:
    """Guardrail 1 (Post-LLM): Verifica que la respuesta no invente precios, horarios o datos fuera del catálogo."""
    norm = normalize_text(reply)

    # Disallow invented prices or currency amounts
    if re.search(r"(\$\s*\d|\b\d+\s*(mil|pesos|cop)\b)", norm):
        return False

    # Disallow invented schedules/hours
    if re.search(r"\b\d{1,2}\s*(:\s*\d{2})?\s*(am|pm|a\.m\.|p\.m\.)\b", norm):
        return False
    if re.search(r"\b(lunes a viernes|lunes a domingo|todos los dias)\b", norm):
        return False

    # Disallow common hallucinated flavors not in the 5-flavor catalog
    unlisted_flavors = [
        "chocolate", "vainilla", "fresa", "mango", "maracuya", "arequipe",
        "mora", "limon", "coco", "oreo", "pistacho", "nutella", "cafe",
        "tiramisu", "brownie", "chicle", "ron con pasas",
    ]
    for uf in unlisted_flavors:
        if re.search(rf"\b{re.escape(uf)}\b", norm):
            return False

    return True


def select_chips(norm_msg: str, mode: str = "default") -> list[str]:
    if mode == "sabores":
        return ["Puntos aliados", "Caja a domicilio", "Hablar con un asesor"]
    if mode == "aliados":
        return ["Ver sabores", "Caja a domicilio", "Hablar con un asesor"]
    if mode == "no_ally":
        return ["Caja a domicilio", "Ver todos los aliados", "Hablar con un asesor"]
    if mode == "domicilio":
        return ["Ver sabores", "Puntos aliados", "Hablar con un asesor"]
    if mode == "asesor":
        return ["Hablar con un asesor", "Ver sabores", "Puntos aliados"]
    return DEFAULT_CHIPS


def build_ally_map_actions(allies: list[dict[str, Any]]) -> list[dict[str, str]]:
    actions: list[dict[str, str]] = []
    for a in allies[:2]:
        lat = a["lat"]
        lng = a["lng"]
        name = a["nombreCorto"]
        actions.append({
            "label": f"Google Maps · {name}",
            "url": f"https://www.google.com/maps/search/?api=1&query={lat},{lng}",
            "type": "maps",
        })
        actions.append({
            "label": f"Waze · {name}",
            "url": f"https://waze.com/ul?ll={lat},{lng}&navigate=yes",
            "type": "waze",
        })
    return actions


def sommelier_recommend(norm_msg: str, catalogo: dict[str, Any]) -> dict[str, Any] | None:
    """Función 2: Sommelier de Paletas / Recomendador de Antojos (B2C)."""
    is_sommelier = re.search(
        r"\b(no\s+(?:sea\s+|este\s+|es\s+)?tan\s+dulce|poco dulce|menos dulce|acida|acido|citrica|refrescante|cremosa|cremoso|"
        r"mas vendida|mas pedida|popular|recomienda|recomiendas|antojo|intolerante|lactosa|"
        r"alergico|alergica|mani|frutos secos|sin leche)\b",
        norm_msg,
    )
    if not is_sommelier:
        return None

    sabores = {s["id"]: s for s in catalogo.get("sabores", [])}

    if re.search(r"\b(lactosa|sin leche|alergico|alergica|mani|frutos secos)\b", norm_msg):
        p1 = sabores.get("lulada", {})
        p2 = sabores.get("pina", {})
        reply = (
            f"Opciones frutales sin lácteos en base: {p1.get('nombre', 'Lulada')} ({p1.get('postre', '')}) y {p2.get('nombre', 'Piña')}.\n"
            "Para alergias estrictas o trazas, confirma antes con un asesor.\n"
            "¿Quieres ver dónde conseguirla cerca de ti?"
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": ["Puntos aliados", "Hablar con un asesor", "Caja a domicilio"],
            "guardrail": "sommelier_alergenos",
            "source": "guardrail",
        }

    if re.search(r"\b(no\s+(?:sea\s+|este\s+|es\s+)?tan\s+dulce|poco dulce|menos dulce|acida|acido|citrica|refrescante)\b", norm_msg):
        p1 = sabores.get("lulada", {})
        p2 = sabores.get("frutos-rojos", {})
        reply = (
            f"Te recomiendo {p1.get('nombre', 'Lulada')} ({p1.get('postre', '')}) o {p2.get('nombre', 'Frutos Rojos')} ({p2.get('postre', '')}).\n"
            "Tienen perfil fresco y menos dulce que las cremosas.\n"
            "¿Quieres ver dónde conseguirla cerca de ti?"
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": ["Puntos aliados", "Caja a domicilio", "Ver todos los sabores"],
            "guardrail": "sommelier_fresco",
            "source": "guardrail",
        }

    if re.search(r"\b(mas vendida|mas pedida|popular|recomienda|recomiendas|antojo|cremosa|cremoso)\b", norm_msg):
        p1 = sabores.get("queso", {})
        p2 = sabores.get("selva-negra", {})
        reply = (
            f"Nuestras favoritas son {p1.get('nombre', 'Queso')} ({p1.get('postre', '')}) y {p2.get('nombre', 'Selva Negra')} ({p2.get('postre', '')}).\n"
            "Son cremosas e inspiradas en postres clásicos.\n"
            "¿Quieres ver dónde conseguirla cerca de ti?"
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": ["Puntos aliados", "Caja a domicilio", "Algo no tan dulce"],
            "guardrail": "sommelier_populares",
            "source": "guardrail",
        }

    return None


def pre_check_guardrails(user_message: str, catalogo: dict[str, Any]) -> dict[str, Any] | None:
    """
    Evalúa reglas determinísticas antes de llamar al modelo.
    Si una regla aplica directamente, responde con 100% precisión sin riesgo de alucinación.
    """
    norm = normalize_text(user_message)

    # 0. Disparadores de flujos guiados: B2B Aliados Comerciales y Pre-cotizador B2C/Corporativo
    if re.search(
        r"\b(ser aliado|nuevo aliado|vender bonamur|vender sus paletas|en mi restaurante|en mi local|en mi cafe|mi cafeteria|mi tienda|socio comercial)\b",
        norm,
    ):
        reply = (
            "¡Qué bien que quieras vender Bonamûr en tu local! (Requisito básico: espacio para congelador o exhibidor).\n"
            "Completa estos 4 datos rápidos para que nuestro equipo comercial te contacte."
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": ["Puntos aliados", "Hablar con un asesor"],
            "guardrail": "flow_aliado_b2b",
            "startFlow": "aliado_b2b",
            "source": "guardrail",
        }

    if re.search(
        r"\b(cotizar|cotizacion|pre-cotizador|precotizador|para evento|para boda|regalo corporativo|regalos empresariales|caja a domicilio|pedir caja)\b",
        norm,
    ):
        reply = (
            "¡Armemos tu pre-cotización en 4 pasos rápidos!\n"
            "Elige las opciones aquí abajo para enviársela lista a un asesor."
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": ["Ver sabores", "Hablar con un asesor"],
            "guardrail": "flow_cotizador",
            "startFlow": "cotizador",
            "source": "guardrail",
        }

    # 1. Consulta por barrio/sector SIN aliado conocido -> Fórmula exacta obligatoria + Maps/Waze
    unserved = find_matching_unserved_place(norm, catalogo)
    if unserved:
        closest = nearest_allies(float(unserved["lat"]), float(unserved["lng"]), catalogo, count=2)
        reply = build_no_ally_reply(format_ally_short(closest[0]), format_ally_short(closest[1]))
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": select_chips(norm, "no_ally"),
            "actions": build_ally_map_actions(closest),
            "guardrail": "grounded_no_ally",
            "source": "guardrail",
        }

    # 2. Pregunta explícita por la localidad de un aliado específico (no inventar que un barrio es una localidad)
    ally_loc = find_matching_ally(norm, catalogo)
    if ally_loc and re.search(r"\blocalidad(es)?\b", norm):
        reply = (
            f"En mi catálogo tengo la zona ({ally_loc['zona']}) y dirección de {ally_loc['nombreCorto']}: {ally_loc['direccion']}.\n"
            "No tengo el dato de la localidad exacta.\n"
            "Si necesitas confirmarla, toca 'Hablar con un asesor'."
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": ["Laurel", "Coyote", "De la Loma", "Hablar con un asesor"],
            "actions": build_ally_map_actions([ally_loc]),
            "guardrail": "grounded_no_localidad",
            "source": "guardrail",
        }

    # 3. Consulta por un aliado específico del catálogo -> Ruta Bonamur con Maps y Waze
    ally = ally_loc
    if ally:
        reply = (
            f"{ally['nombre']} ({ally['zona']}): {ally['direccion']}.\n"
            f"Horario: según atención del restaurante | IG: {ally['instagram']}.\n"
            "Abre tu ruta directa abajo o pide caja a domicilio."
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": select_chips(norm, "aliados"),
            "actions": build_ally_map_actions([ally]),
            "guardrail": "grounded_ally_detail",
            "source": "guardrail",
        }

    # 4. Listar los 6 aliados completos cuando preguntan por aliados, puntos, localidades, zonas o dónde encontrarlos
    if re.search(
        r"\b(aliado|aliados|punto|puntos|localidad|localidades|zonas|sectores|barrios|donde|ubicacion|ubicaciones)\b",
        norm,
    ) and not re.search(
        r"\b(tienen punto en|estan en|hay en|aliado en|punto en|llegan a)\b", norm
    ):
        aliados = catalogo.get("aliados", [])
        first_three = ", ".join(f"{a['nombreCorto']} ({a['zona']})" for a in aliados[:3])
        next_three = ", ".join(f"{a['nombreCorto']} ({a['zona']})" for a in aliados[3:6])
        reply = (
            f"Nuestros 6 aliados están en: {first_three},\n"
            f"{next_three}.\n"
            "Toca un aliado abajo para ver dirección o pide caja a domicilio."
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": ["Laurel", "Coyote", "La Casona de Luis", "Mi Finca", "Mao Res", "De la Loma"],
            "guardrail": "grounded_all_allies",
            "source": "guardrail",
        }

    # 3. Pregunta de ubicación genérica con "en <lugar>" que no coincide con ningún aliado
    if not ally and re.search(r"\b(tienen punto en|estan en|hay en|aliado en|punto en|llegan a)\b", norm):
        aliados = catalogo.get("aliados", [])
        a1 = format_ally_short(aliados[5]) if len(aliados) > 5 else format_ally_short(aliados[0])  # De la Loma (centro)
        a2 = format_ally_short(aliados[4]) if len(aliados) > 4 else format_ally_short(aliados[1])  # Mao Res (Polo)
        reply = build_no_ally_reply(a1, a2)
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": select_chips(norm, "no_ally"),
            "guardrail": "grounded_unknown_sector",
            "source": "guardrail",
        }

    # 4. Preguntas fuera de catálogo (precios, horarios, ingredientes, reclamos)
    out_intent = detect_out_of_catalog_intent(norm)
    if out_intent == "precios":
        reply = (
            "No tengo precios cargados en este catálogo.\n"
            "Con gusto un asesor te confirma valores y disponibilidad.\n"
            "Usa el botón 'Hablar con un asesor' aquí abajo."
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": select_chips(norm, "asesor"),
            "guardrail": "grounded_no_prices",
            "source": "guardrail",
        }
    if out_intent == "horarios":
        reply = (
            "Los horarios dependen de cada restaurante aliado.\n"
            "Si necesitas confirmar uno o pedir caja a domicilio, un asesor te ayuda.\n"
            "Usa el botón 'Hablar con un asesor' aquí abajo."
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": select_chips(norm, "asesor"),
            "guardrail": "grounded_no_hours",
            "source": "guardrail",
        }
    if out_intent == "ingredientes":
        reply = (
            "No tengo la lista detallada de ingredientes o alérgenos en este catálogo.\n"
            "Un asesor puede confirmarte cada detalle antes de tu pedido.\n"
            "Toca 'Hablar con un asesor' para atenderte."
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": select_chips(norm, "asesor"),
            "guardrail": "grounded_no_ingredients",
            "source": "guardrail",
        }
    if out_intent == "asesor":
        reply = (
            "Para reclamos, eventos o pedidos específicos te atiende nuestro equipo.\n"
            "Toca el botón fijo 'Hablar con un asesor' aquí abajo y te respondemos rápido."
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": select_chips(norm, "asesor"),
            "guardrail": "human_escalation",
            "source": "guardrail",
        }

    # 6. Función 2: Sommelier de Paletas
    sommelier = sommelier_recommend(norm, catalogo)
    if sommelier is not None:
        return sommelier

    # 7. Preguntas explícitas por sabores
    if re.search(r"\b(sabor|sabores|menu|carta|paleta|paletas|helado|helados|top)\b", norm):
        sabores = ", ".join(s["nombre"] for s in catalogo.get("sabores", []))
        reply = (
            f"Nuestras 5 paletas top son: {sabores}.\n"
            "Todas son paletas artesanales inspiradas en postres.\n"
            "¿Te muestro dónde encontrarlas o prefieres caja a domicilio?"
        )
        return {
            "reply": enforce_max_three_lines(reply),
            "chips": select_chips(norm, "sabores"),
            "guardrail": "grounded_sabores",
            "source": "guardrail",
        }

    return None


def post_check_guardrails(
    raw_reply: str,
    user_message: str,
    catalogo: dict[str, Any],
) -> dict[str, Any]:
    """
    Valida y recorta cualquier respuesta proveniente del LLM antes de enviarla al usuario.
    """
    norm_msg = normalize_text(user_message)
    if not is_reply_grounded(raw_reply, catalogo):
        fallback = (
            "Solo puedo responder con los 5 sabores top y 6 aliados de Bonamûr.\n"
            "Para otros detalles, precios o pedidos especiales toca 'Hablar con un asesor'."
        )
        return {
            "reply": enforce_max_three_lines(fallback),
            "chips": DEFAULT_CHIPS,
            "guardrail": "post_llm_blocked_ungrounded",
            "source": "guardrail_fallback",
        }

    trimmed = enforce_max_three_lines(raw_reply)
    mode = "default"
    if "sabor" in norm_msg:
        mode = "sabores"
    elif "aliado" in norm_msg or "donde" in norm_msg or "punto" in norm_msg:
        mode = "aliados"
    elif "domicilio" in norm_msg or "caja" in norm_msg:
        mode = "domicilio"

    return {
        "reply": trimmed,
        "chips": select_chips(norm_msg, mode),
        "guardrail": "post_llm_validated",
        "source": "anthropic",
    }


def build_system_prompt(catalogo: dict[str, Any]) -> str:
    return (
        "Eres el asistente virtual oficial de Bonamûr ('Convertimos postres en paleta').\n"
        "REGLAS ESTRICTAS:\n"
        "1. CERO INVENTOS: Responde ÚNICAMENTE usando el siguiente JSON de catálogo. "
        "No inventes sabores, aliados, barrios, precios, horarios ni ingredientes.\n"
        "2. Si preguntan por un barrio o sector sin aliado, responde EXACTAMENTE: "
        "'Aún no tenemos aliado en ese sector, pero los más cercanos son [X] y [Y], o podemos enviarte una caja a domicilio.'\n"
        "3. MÁXIMO 3 LÍNEAS de texto cortas y claras. NO uses asteriscos (**) ni Markdown.\n"
        "4. Si no tienes un dato en el JSON (precios, horarios, ingredientes, reclamos), indica que toquen 'Hablar con un asesor'.\n\n"
        f"CATÁLOGO JSON:\n{json.dumps(catalogo, ensure_ascii=False)}"
    )
