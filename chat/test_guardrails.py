import json
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from chat.guardrails import (
    enforce_max_three_lines,
    load_catalogo,
    post_check_guardrails,
    pre_check_guardrails,
)
from chat.server import ALIADOS_LEADS_PATH, BonamurHandler, INBOX_PATH

BASE_DIR = Path(__file__).resolve().parent.parent


def assert_max_3_lines(text: str, label: str) -> None:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    assert 1 <= len(lines) <= 3, f"[{label}] Esperado 1-3 líneas, obtuvo {len(lines)}: {text!r}"


def run_unit_tests() -> None:
    catalogo = load_catalogo()

    # 1. Cero inventos: barrio sin aliado conocido -> fórmula exacta
    res_chap = pre_check_guardrails("¿Tienen punto en Chapinero?", catalogo)
    assert res_chap is not None
    assert res_chap["reply"].startswith(
        "Aún no tenemos aliado en ese sector, pero los más cercanos son "
    ), res_chap["reply"]
    assert res_chap["reply"].endswith("o podemos enviarte una caja a domicilio."), res_chap["reply"]
    assert_max_3_lines(res_chap["reply"], "Chapinero")
    assert len(res_chap["chips"]) >= 2

    # 2. Cero inventos: barrio sin aliado desconocido -> fórmula exacta
    res_unk = pre_check_guardrails("¿Tienen punto en El Campín?", catalogo)
    assert res_unk is not None
    assert "Aún no tenemos aliado en ese sector, pero los más cercanos son " in res_unk["reply"]
    assert_max_3_lines(res_unk["reply"], "Sector desconocido")

    # 3. Cero inventos: sabores del catálogo únicamente
    res_sab = pre_check_guardrails("¿Qué sabores tienen?", catalogo)
    assert res_sab is not None
    for s in ["Selva Negra", "Queso", "Piña", "Frutos Rojos", "Lulada"]:
        assert s in res_sab["reply"], f"Falta sabor {s}"
    assert_max_3_lines(res_sab["reply"], "Sabores")

    # 3b. Cero inventos: "Ver todos los aliados" muestra los 6 completos en <= 3 líneas
    res_all = pre_check_guardrails("Ver todos los aliados", catalogo)
    assert res_all is not None
    for nombre in ["Laurel", "Coyote", "La Casona de Luis", "Mi Finca", "Mao Res", "De la Loma"]:
        assert nombre in res_all["reply"], f"Falta aliado {nombre} en: {res_all['reply']}"
    assert_max_3_lines(res_all["reply"], "Todos los aliados")

    # 3c. Cero inventos: "localidad" no confunde barrio con localidad
    res_loc = pre_check_guardrails("en q localidad esta coyote", catalogo)
    assert res_loc is not None
    assert "localidad de ciudad" not in res_loc["reply"].lower()
    assert "no tengo el dato de la localidad" in res_loc["reply"].lower()
    assert_max_3_lines(res_loc["reply"], "Localidad Coyote")

    # 3d. Pregunta por localidades en plural ("hola en que localidades tienen helados") -> lista zonas de los 6 aliados
    res_locs = pre_check_guardrails("hola en que localidades tienen helados", catalogo)
    assert res_locs is not None
    for nombre in ["Laurel", "Coyote", "La Casona de Luis", "Mi Finca", "Mao Res", "De la Loma"]:
        assert nombre in res_locs["reply"], f"Falta aliado {nombre} en: {res_locs['reply']}"
    assert_max_3_lines(res_locs["reply"], "Localidades plural")

    # 3e. Sin asteriscos ** en respuestas
    assert "**" not in enforce_max_three_lines("Hola **Bonamûr**")

    # 3f. Función 1: Parque Simón Bolívar -> devuelve aliados cercanos + botones Maps y Waze
    res_psb = pre_check_guardrails("Algo cerca al Parque Simón Bolívar", catalogo)
    assert res_psb is not None
    assert any(a["type"] == "maps" for a in res_psb.get("actions", []))
    assert any(a["type"] == "waze" for a in res_psb.get("actions", []))
    assert_max_3_lines(res_psb["reply"], "Parque Simón Bolívar")

    # 3g. Función 2: Sommelier de Paletas
    res_som1 = pre_check_guardrails("Algo que no sea tan dulce", catalogo)
    assert res_som1 is not None and "Lulada" in res_som1["reply"]
    assert "¿Quieres ver dónde conseguirla cerca de ti?" in res_som1["reply"]
    res_som2 = pre_check_guardrails("¿Cuál es la más vendida?", catalogo)
    assert res_som2 is not None and "Queso" in res_som2["reply"]
    res_som3 = pre_check_guardrails("Soy intolerante a la lactosa", catalogo)
    assert res_som3 is not None and "asesor" in res_som3["reply"].lower()

    # 3h. Función 3 y 4: Disparadores de flujos guiados
    res_cot = pre_check_guardrails("Quiero cotizar un evento", catalogo)
    assert res_cot is not None and res_cot.get("startFlow") == "cotizador"
    res_b2b = pre_check_guardrails("Quiero ser aliado en mi restaurante", catalogo)
    assert res_b2b is not None and res_b2b.get("startFlow") == "aliado_b2b"

    # 4. Cero inventos: preguntas fuera de catálogo (precios, horarios, ingredientes)
    for q in ["¿Cuánto valen las paletas?", "¿A qué hora abren?", "¿Tienen azúcar?"]:
        res_out = pre_check_guardrails(q, catalogo)
        assert res_out is not None, f"No bloqueó pregunta fuera de catálogo: {q}"
        assert "asesor" in res_out["reply"].lower(), res_out["reply"]
        assert_max_3_lines(res_out["reply"], q)

    # 5. Guardrail Post-LLM: bloquea precios, horarios y sabores inventados por el LLM
    hallucinated_price = post_check_guardrails("Cada paleta vale $12.000 pesos.", "¿Qué me recomiendas?", catalogo)
    assert hallucinated_price["guardrail"] == "post_llm_blocked_ungrounded"
    assert "$12.000" not in hallucinated_price["reply"]
    assert_max_3_lines(hallucinated_price["reply"], "Post-LLM price")

    hallucinated_flavor = post_check_guardrails("Prueba nuestra paleta de Maracuyá y Chocolate.", "Recomiéndame", catalogo)
    assert hallucinated_flavor["guardrail"] == "post_llm_blocked_ungrounded"
    assert "Maracuyá" not in hallucinated_flavor["reply"]

    hallucinated_hours = post_check_guardrails("Abrimos de 9am a 8pm todos los días.", "Info", catalogo)
    assert hallucinated_hours["guardrail"] == "post_llm_blocked_ungrounded"
    assert "9am" not in hallucinated_hours["reply"]

    # 6. Guardrail 2: máximo 3 líneas en respuestas largas del LLM
    long_llm = "\n".join([f"Línea {i} de Bonamûr." for i in range(1, 9)])
    trimmed = post_check_guardrails(long_llm, "Cuéntame de la marca", catalogo)
    assert_max_3_lines(trimmed["reply"], "Truncate 8 lines")
    assert len(trimmed["chips"]) >= 2

    # 7. Guardrail 3: botón fijo 'Hablar con un asesor' presente en el widget
    widget_js = (BASE_DIR / "chat" / "widget.js").read_text(encoding="utf-8")
    assert "Hablar con un asesor" in widget_js
    assert "bonamur-human-bar" in widget_js


def run_http_tests() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), BonamurHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base = f"http://127.0.0.1:{port}"

        # Health check (sin exponer la clave)
        with urllib.request.urlopen(f"{base}/api/health", timeout=5) as r:
            health = json.loads(r.read().decode("utf-8"))
            assert health["ok"] is True
            assert health["hasApiKey"] is True
            assert "sk-ant-" not in json.dumps(health)

        # Seguridad: NoBorrar bloqueado por HTTP
        try:
            urllib.request.urlopen(f"{base}/NoBorrar/Api/Api%20SK%20antropic", timeout=5)
            raise AssertionError("NoBorrar debería estar bloqueado (403)")
        except urllib.error.HTTPError as e:
            assert e.code == 403, f"Esperado 403, obtuvo {e.code}"

        # Chat endpoint con guardrail de barrio sin aliado
        req = urllib.request.Request(
            f"{base}/api/chat",
            data=json.dumps({"message": "¿Tienen punto en Usaquén?"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            chat_res = json.loads(r.read().decode("utf-8"))
            assert "Aún no tenemos aliado en ese sector, pero los más cercanos son " in chat_res["reply"]
            assert_max_3_lines(chat_res["reply"], "HTTP /api/chat Usaquén")
            assert len(chat_res["chips"]) >= 2

        # Escalamiento humano (/api/asesor)
        backup_inbox = INBOX_PATH.read_text(encoding="utf-8") if INBOX_PATH.exists() else None
        try:
            req_asesor = urllib.request.Request(
                f"{base}/api/asesor",
                data=json.dumps({
                    "nombre": "Prueba Guardrail",
                    "contacto": "3000000000",
                    "mensaje": "Prueba de escalamiento humano",
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_asesor, timeout=5) as r:
                asesor_res = json.loads(r.read().decode("utf-8"))
                assert asesor_res["ok"] is True
                assert_max_3_lines(asesor_res["reply"], "HTTP /api/asesor")
        finally:
            if backup_inbox is None:
                if INBOX_PATH.exists():
                    INBOX_PATH.unlink()
            else:
                INBOX_PATH.write_text(backup_inbox, encoding="utf-8")

        # Pre-cotizador (/api/cotizacion) -> genera link WhatsApp
        backup_inbox2 = INBOX_PATH.read_text(encoding="utf-8") if INBOX_PATH.exists() else None
        try:
            req_cot = urllib.request.Request(
                f"{base}/api/cotizacion",
                data=json.dumps({
                    "ocasion": "Regalo corporativo",
                    "cantidad": "Caja de 12 paletas",
                    "fechaZona": "Viernes, Chapinero",
                    "empaque": "Empaque térmico",
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_cot, timeout=5) as r:
                cot_res = json.loads(r.read().decode("utf-8"))
                assert cot_res["ok"] is True
                assert any(a["type"] == "whatsapp" and "wa.me" in a["url"] for a in cot_res["actions"])
                assert_max_3_lines(cot_res["reply"], "HTTP /api/cotizacion")
        finally:
            if backup_inbox2 is None:
                if INBOX_PATH.exists():
                    INBOX_PATH.unlink()
            else:
                INBOX_PATH.write_text(backup_inbox2, encoding="utf-8")

        # Captación B2B (/api/aliado-lead)
        backup_leads = ALIADOS_LEADS_PATH.read_text(encoding="utf-8") if ALIADOS_LEADS_PATH.exists() else None
        try:
            req_b2b = urllib.request.Request(
                f"{base}/api/aliado-lead",
                data=json.dumps({
                    "negocio": "Café Prueba",
                    "zona": "Usaquén",
                    "tipoLocal": "Café / Panadería",
                    "telefono": "3001112233",
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_b2b, timeout=5) as r:
                b2b_res = json.loads(r.read().decode("utf-8"))
                assert b2b_res["ok"] is True
                assert_max_3_lines(b2b_res["reply"], "HTTP /api/aliado-lead")
        finally:
            if backup_leads is None:
                if ALIADOS_LEADS_PATH.exists():
                    ALIADOS_LEADS_PATH.unlink()
            else:
                ALIADOS_LEADS_PATH.write_text(backup_leads, encoding="utf-8")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    run_unit_tests()
    run_http_tests()
    print("OK: Todas las pruebas de Guardrails (1, 2, 3) y seguridad HTTP pasaron.")
