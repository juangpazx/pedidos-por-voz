"""Turn a bar's WhatsApp message (typed or transcribed) into a validated order.

Two engines:
  * extract_claude: Claude with a JSON schema whose product ids are an enum built
    from the catalog, so the model physically cannot invent a product.
  * extract_rules: the deterministic fallback (alias matching + number words).
    Used when the API is down, and as the baseline in the eval.
"""
import json
import os
import re
import time
import unicodedata
from pathlib import Path

import anthropic

CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text("utf-8"))
PRODUCTS = {p["id"]: p for p in CATALOG["products"]}
CUSTOMERS = {c["id"]: c for c in CATALOG["customers"]}

MODEL = os.environ.get("PEDIDOS_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("PEDIDOS_EFFORT", "low")
PRICE_IN, PRICE_OUT = 4.00, 20.00  # USD per million tokens, claude-opus-5-5

SYSTEM = f"""Eres el sistema que toma los pedidos de {CATALOG["company"]}, una distribuidora de bebidas y suministros para bares y restaurantes de Malaga.

Los bares mandan pedidos por WhatsApp. Casi siempre es un audio pasado a texto por un reconocedor de voz, asi que trae palabras mal oidas ("cruz campo" por Cruzcampo, "alambra" por Alhambra, "coca cola cero" por Coca-Cola Zero), numeros escritos en letra y habla andaluza. Interpretalo por el sentido, como un comercial con anos en la ruta.

Catalogo (id | producto | formato | como lo suelen llamar):
{chr(10).join(f'{p["id"]} | {p["name"]} | {p["unit"]} | {", ".join(p["aliases"])}' for p in CATALOG["products"])}

Reglas, en este orden:
1. No anadas nada que el mensaje no pida. Un producto entra solo si el bar lo nombra o dice "lo de siempre".
2. Si hay pedido abierto, devuelve el pedido COMPLETO resultante: el abierto con los cambios del mensaje (anadir, quitar, cambiar cantidades). Si el mensaje no lo cambia, devuelvelo igual.
3. "Lo de siempre" sin producto = todo el pedido habitual. "Lo de siempre de X" = la cantidad habitual de X. "Lo de siempre pero..." = el habitual con ese cambio.
4. Si no dice cuantos, pon 1 y marca qty_guessed. "Un par" = 2, "media docena" = 6. "Otro" o "uno mas" suma 1 a lo que ya habia.
5. Si el bar se corrige ("dos, no, tres"), vale lo ultimo que dice.
6. Lo que pida y no este en el catalogo va en not_found, con sus palabras. Nunca lo cambies por otro producto parecido.
7. phrase es el trozo literal del mensaje que pide ese producto, o "pedido abierto" si viene del pedido anterior."""

SCHEMA = {
    "type": "object",
    "properties": {
        "lines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "enum": list(PRODUCTS)},
                    "qty": {"type": "integer"},
                    "phrase": {"type": "string"},
                    "qty_guessed": {"type": "boolean"},
                },
                "required": ["id", "qty", "phrase", "qty_guessed"],
                "additionalProperties": False,
            },
        },
        "not_found": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["lines", "not_found"],
    "additionalProperties": False,
}

_client = None


def client():
    global _client
    _client = _client or anthropic.Anthropic()
    return _client


def fmt(lines):
    return ", ".join(f"{q} x {i}" for i, q in lines.items()) or "ninguno"


def clean(lines):
    """Merge duplicates and drop impossible quantities. Returns {id: qty}."""
    out = {}
    for line in lines:
        q = int(line["qty"])
        if line["id"] in PRODUCTS and 0 < q < 1000:
            out[line["id"]] = out.get(line["id"], 0) + q
    return out


def extract_claude(text, customer, pending=None):
    user = (
        f'Cliente: {customer["name"]}\n'
        f'Pedido habitual: {fmt(customer.get("usual", {}))}\n'
        f"Pedido abierto sin confirmar: {fmt(pending or {})}\n\n"
        f'Mensaje:\n"""{text}"""'
    )
    t0 = time.perf_counter()
    r = client().beta.messages.create(
        model=MODEL,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
    )
    if r.stop_reason != "end_turn":
        raise RuntimeError(f"stop_reason={r.stop_reason}")
    data = json.loads(next(b.text for b in r.content if b.type == "text"))
    u = r.usage
    tokens_in = u.input_tokens + (u.cache_creation_input_tokens or 0) * 1.25 + (u.cache_read_input_tokens or 0) * 0.1
    return {
        "lines": clean(data["lines"]),
        "detail": data["lines"],
        "not_found": data["not_found"],
        "engine": "claude",
        "ms": round((time.perf_counter() - t0) * 1000),
        "usd": (tokens_in * PRICE_IN + u.output_tokens * PRICE_OUT) / 1e6,
    }


# ---------- deterministic fallback, ported from the browser demo ----------
NUM = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
       "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "quince": 15, "veinte": 20,
       "treinta": 30, "cuarenta": 40, "un par": 2, "media docena": 6}
NRE = re.compile(r"\b(media docena|un par|\d+|" + "|".join(k for k in NUM if " " not in k) + r")\b")
REM = re.compile(r"\b(quita|quitame|quitale|quitar|no me pongas|no me mandes|elimina|borra|sin)\b")


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


ALIASES = sorted(
    ((norm(a), p["id"]) for p in CATALOG["products"] for a in [p["name"], *p["aliases"]] if len(a) > 2),
    key=lambda x: -len(x[0]),
)


def extract_rules(text, customer, pending=None):
    t0 = time.perf_counter()
    t = norm(text)
    taken, hits = [], []
    for alias, pid in ALIASES:
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", t):
            s, e = m.span()
            if not any(s < y and e > x for x, y in taken):
                taken.append((s, e))
                hits.append((s, e, pid))
    hits.sort()
    lines, prev = dict(pending or {}), 0
    usual = customer.get("usual", {})
    if re.search(r"lo de siempre(?!\s+de\s)", t):
        for pid, q in usual.items():
            lines.setdefault(pid, q)
    for s, e, pid in hits:
        near = re.split(r"[,.;]| y | pero ", t[prev:s])[-1]
        prev = e
        if REM.search(near):
            lines.pop(pid, None)
            continue
        nums = NRE.findall(near)
        if nums:
            q = int(nums[-1]) if nums[-1].isdigit() else NUM[nums[-1]]
        elif "lo de siempre" in near:
            q = usual.get(pid, 1)
        else:
            q = 1
        lines[pid] = q
    return {"lines": lines, "detail": [], "not_found": [], "engine": "rules",
            "ms": round((time.perf_counter() - t0) * 1000), "usd": 0.0}


def extract(text, customer, pending=None):
    """Claude first; rules if the API fails, so an order is never lost."""
    try:
        return extract_claude(text, customer, pending)
    except Exception as e:  # API down, no credentials, refusal, bad JSON: the bar still gets an answer

        out = extract_rules(text, customer, pending)
        out["fallback_reason"] = str(e)[:200]
        return out


def summary(customer, lines):
    rows = [f'- {q} x {PRODUCTS[i]["name"]} ({PRODUCTS[i]["unit"]})' for i, q in lines.items()]
    total = sum(q * PRODUCTS[i]["price"] for i, q in lines.items())
    return f'{customer["name"]}, te preparo para mañana:\n' + "\n".join(rows) + f"\nTotal: {total:.2f} € + IVA\n¿Lo confirmo?"


if __name__ == "__main__":
    pepe = CUSTOMERS["pepe"]
    assert extract_rules("tres cajas de coca cola y dos de fanta", pepe)["lines"] == {"coca33": 3, "fanta": 2}
    assert extract_rules("lo de siempre", pepe)["lines"] == pepe["usual"]
    assert extract_rules("quitame la fanta", pepe, {"coca33": 3, "fanta": 2})["lines"] == {"coca33": 3}
    print("rules ok")
