import json
import mimetypes
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from chat.guardrails import (
    build_system_prompt,
    load_catalogo,
    post_check_guardrails,
    pre_check_guardrails,
)

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "chat" / "config.json"
INBOX_PATH = BASE_DIR / "chat" / "asesor-inbox.jsonl"
ALIADOS_LEADS_PATH = BASE_DIR / "chat" / "aliados-leads.jsonl"


def load_config() -> dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_api_key(config: dict[str, Any]) -> str:
    key_rel = config.get("apiKeyFile", "NoBorrar/Api/Api SK antropic")
    key_path = BASE_DIR / key_rel
    if not key_path.exists():
        return ""
    return key_path.read_text(encoding="utf-8").strip()


def call_anthropic(
    user_message: str,
    history: list[dict[str, str]],
    catalogo: dict[str, Any],
    config: dict[str, Any],
    api_key: str,
) -> str:
    messages: list[dict[str, str]] = []
    for item in history[-6:]:
        role = item.get("role")
        content = str(item.get("content", "")).strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_message})

    payload = {
        "model": config.get("model", "claude-haiku-4-5"),
        "max_tokens": int(config.get("maxTokens", 220)),
        "system": build_system_prompt(catalogo),
        "messages": messages,
    }

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=20) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        blocks = body.get("content", [])
        text_parts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
        return "\n".join(part for part in text_parts if part).strip()


def process_chat_message(
    user_message: str,
    history: list[dict[str, str]] | None = None,
    use_llm: bool = True,
) -> dict[str, Any]:
    history = history or []
    catalogo = load_catalogo()
    config = load_config()

    # 1. Pre-LLM deterministic guardrails
    pre_result = pre_check_guardrails(user_message, catalogo)
    if pre_result is not None:
        return pre_result

    # 2. Call Anthropic if key exists and use_llm is enabled
    api_key = load_api_key(config) if use_llm else ""
    if api_key:
        try:
            raw_reply = call_anthropic(user_message, history, catalogo, config, api_key)
            if raw_reply:
                return post_check_guardrails(raw_reply, user_message, catalogo)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError):
            pass

    # 3. Grounded fallback if API is unreachable or key missing
    fallback = (
        "¡Hola! En Bonamûr convertimos postres en paleta.\n"
        "Puedo contarte nuestros 5 sabores top, los 6 puntos aliados o la caja a domicilio.\n"
        "Elige una opción abajo o toca 'Hablar con un asesor'."
    )
    return post_check_guardrails(fallback, user_message, catalogo)


class BonamurHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.end_headers()

    def _send_json(self, status: int, data: dict[str, Any]) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 64_000:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def do_GET(self) -> None:
        if self.path == "/api/health":
            config = load_config()
            api_key = load_api_key(config)
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "model": config.get("model"),
                    "hasApiKey": bool(api_key),
                },
            )
            return

        # Block direct web access to NoBorrar/
        if self.path.lower().startswith("/noborrar"):
            self.send_error(HTTPStatus.FORBIDDEN, "Access denied")
            return

        super().do_GET()

    def do_POST(self) -> None:
        if self.path == "/api/chat":
            try:
                body = self._read_json_body()
                msg = str(body.get("message", "")).strip()
                if not msg:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Mensaje vacío"})
                    return
                history = body.get("history", [])
                if not isinstance(history, list):
                    history = []
                result = process_chat_message(msg, history=history, use_llm=True)
                self._send_json(HTTPStatus.OK, result)
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            return

        if self.path == "/api/asesor":
            try:
                body = self._read_json_body()
                nombre = str(body.get("nombre", "")).strip()
                contacto = str(body.get("contacto", "")).strip()
                mensaje = str(body.get("mensaje", "")).strip()
                if not nombre or not contacto or not mensaje:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "Completa nombre, contacto y tu mensaje."},
                    )
                    return

                record = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "nombre": nombre,
                    "contacto": contacto,
                    "mensaje": mensaje,
                }
                with INBOX_PATH.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")

                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "reply": (
                            f"¡Gracias, {nombre}! Recibimos tu solicitud.\n"
                            "Un asesor de Bonamûr se comunicará contigo pronto.\n"
                            "¿Deseas consultar algo más del catálogo?"
                        ),
                    },
                )
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            return

        if self.path == "/api/cotizacion":
            try:
                body = self._read_json_body()
                ocasion = str(body.get("ocasion", "")).strip()
                cantidad = str(body.get("cantidad", "")).strip()
                fecha_zona = str(body.get("fechaZona", "")).strip()
                empaque = str(body.get("empaque", "")).strip()
                if not ocasion or not cantidad or not fecha_zona or not empaque:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "Completa los 4 pasos de la pre-cotización."},
                    )
                    return

                record = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "tipo": "cotizacion",
                    "ocasion": ocasion,
                    "cantidad": cantidad,
                    "fechaZona": fecha_zona,
                    "empaque": empaque,
                }
                with INBOX_PATH.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")

                catalogo = load_catalogo()
                wa_num = str(catalogo.get("asesor", {}).get("whatsapp", "")).strip()
                wa_text = urllib.parse.quote(
                    f"Hola Bonamûr, quiero cotizar: Ocasión: {ocasion} | Cantidad: {cantidad} | Fecha/Zona: {fecha_zona} | Empaque: {empaque}"
                )
                wa_url = f"https://wa.me/{wa_num}?text={wa_text}" if wa_num else f"https://wa.me/?text={wa_text}"

                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "reply": (
                            f"Pre-cotización lista: {cantidad} para {ocasion} ({fecha_zona}).\n"
                            f"Incluye: {empaque}. Un asesor confirma el valor final y pago.\n"
                            "Toca el botón de abajo para enviarla por WhatsApp."
                        ),
                        "actions": [
                            {"label": "Enviar por WhatsApp", "url": wa_url, "type": "whatsapp"}
                        ],
                    },
                )
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            return

        if self.path == "/api/aliado-lead":
            try:
                body = self._read_json_body()
                negocio = str(body.get("negocio", "")).strip()
                zona = str(body.get("zona", "")).strip()
                tipo_local = str(body.get("tipoLocal", "")).strip()
                telefono = str(body.get("telefono", "")).strip()
                if not negocio or not zona or not tipo_local or not telefono:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "Completa todos los datos de tu negocio."},
                    )
                    return

                record = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "tipo": "aliado_b2b",
                    "negocio": negocio,
                    "zona": zona,
                    "tipoLocal": tipo_local,
                    "telefono": telefono,
                }
                with ALIADOS_LEADS_PATH.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")

                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "reply": (
                            f"¡Gracias! Registramos a {negocio} ({tipo_local} en {zona}).\n"
                            "Requisito básico: espacio para congelador o exhibidor Bonamûr.\n"
                            "Nuestro equipo comercial te contactará al " + telefono + "."
                        ),
                    },
                )
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Endpoint not found")


def run_server() -> None:
    config = load_config()
    port = int(os.environ.get("PORT", config.get("port", 3000)))
    server = ThreadingHTTPServer(("127.0.0.1", port), BonamurHandler)
    print(f"Servidor Bonamûr activo en http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
