"""HTTP API + WhatsApp Cloud API webhook.

    uvicorn server:app --reload            (run from app/)

Env:
    ANTHROPIC_API_KEY        or an `ant auth login` profile
    WA_TOKEN                 Meta access token (WhatsApp Cloud API)
    WA_PHONE_ID              the test number's phone_number_id
    WA_VERIFY_TOKEN          any string, also typed in Meta's webhook settings
"""
import csv
import io
import json
import os
import re
import sqlite3
import urllib.request
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from extract import CUSTOMERS, PRODUCTS, extract, norm, summary

app = FastAPI(title="Pedidos por voz")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

db = sqlite3.connect(os.environ.get("PEDIDOS_DB", "pedidos.db"), check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, customer TEXT, lines TEXT, "
           "status TEXT, source TEXT, heard TEXT, engine TEXT, created TEXT)")
YES = re.compile(r"^(si|vale|ok|okey|confirma|confirmalo|perfecto|dale|correcto|de acuerdo)\b[\s!.,a-z]*$")
WA = "https://graph.facebook.com/v21.0"


def pending_of(customer_id):
    row = db.execute("SELECT id, lines FROM orders WHERE customer=? AND status='pending' ORDER BY id DESC LIMIT 1",
                     (customer_id,)).fetchone()
    return (row[0], json.loads(row[1])) if row else (None, None)


def handle(customer, text, source):
    """One incoming message: confirm the open order, or (re)build it. Returns the reply text."""
    oid, pending = pending_of(customer["id"])
    if pending and YES.match(norm(text).strip()):
        db.execute("UPDATE orders SET status='confirmed' WHERE id=?", (oid,))
        db.commit()
        return f"Hecho. Pedido P-{oid:04d} confirmado. Sale mañana. Gracias."
    out = extract(text, customer, pending)
    if not out["lines"]:
        missing = ", ".join(out["not_found"])
        return f"No tenemos {missing}." if missing else "No he entendido el pedido. ¿Me lo repites?"
    now = datetime.now().isoformat(timespec="seconds")
    if oid:
        db.execute("UPDATE orders SET lines=?, heard=?, engine=? WHERE id=?",
                   (json.dumps(out["lines"]), text, out["engine"], oid))
    else:
        db.execute("INSERT INTO orders (customer, lines, status, source, heard, engine, created) VALUES (?,?,?,?,?,?,?)",
                   (customer["id"], json.dumps(out["lines"]), "pending", source, text, out["engine"], now))
    db.commit()
    reply = summary(customer, out["lines"])
    if out["not_found"]:
        reply += f'\n(No tenemos: {", ".join(out["not_found"])})'
    return reply


# ---------- plain API, used by the web demo ----------
class ParseIn(BaseModel):
    customer: str
    message: str
    pending: dict[str, int] | None = None


@app.post("/api/parse")
def parse(body: ParseIn):
    """Stateless: message in, order out. Nothing is stored."""
    if body.customer not in CUSTOMERS:
        raise HTTPException(404, "unknown customer")
    out = extract(body.message, CUSTOMERS[body.customer], body.pending)
    out["total"] = round(sum(q * PRODUCTS[i]["price"] for i, q in out["lines"].items()), 2)
    return out


@app.post("/api/transcribe")
async def transcribe_upload(audio: UploadFile):
    from transcribe import transcribe
    return {"text": transcribe(await audio.read())}


@app.get("/api/orders.csv", response_class=PlainTextResponse)
def orders_csv():
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(["order", "created", "customer", "status", "product", "qty", "unit_price", "heard", "engine"])
    for oid, created, cust, status, lines, heard, engine in db.execute(
            "SELECT id, created, customer, status, lines, heard, engine FROM orders ORDER BY id"):
        for pid, q in json.loads(lines).items():
            w.writerow([f"P-{oid:04d}", created, CUSTOMERS[cust]["name"], status, PRODUCTS[pid]["name"], q,
                        PRODUCTS[pid]["price"], heard, engine])
    return f.getvalue()


# ---------- WhatsApp Cloud API ----------
def wa(path, payload=None):
    req = urllib.request.Request(f"{WA}/{path}" if not path.startswith("http") else path,
                                 data=json.dumps(payload).encode() if payload else None,
                                 headers={"Authorization": f'Bearer {os.environ["WA_TOKEN"]}',
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
    return body if path.startswith("http") else json.loads(body)


@app.get("/webhook", response_class=PlainTextResponse)
def verify(request: Request):
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == os.environ.get("WA_VERIFY_TOKEN"):
        return q.get("hub.challenge", "")
    raise HTTPException(403)


@app.post("/webhook")
async def incoming(request: Request):
    data = await request.json()
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                phone = msg["from"]
                customer = next((c for c in CUSTOMERS.values() if c["phone"] == phone),
                                {"id": phone, "name": "Cliente " + phone[-4:], "usual": {}})
                CUSTOMERS.setdefault(customer["id"], customer)
                if msg["type"] == "text":
                    text, source = msg["text"]["body"], "whatsapp_text"
                elif msg["type"] == "audio":
                    from transcribe import transcribe
                    url = wa(msg["audio"]["id"])["url"]
                    text, source = transcribe(wa(url)), "whatsapp_audio"
                else:
                    continue
                reply = handle(customer, text, source)
                if source == "whatsapp_audio":
                    reply = f'He entendido: "{text}"\n\n{reply}'
                wa(f'{os.environ["WA_PHONE_ID"]}/messages',
                   {"messaging_product": "whatsapp", "to": phone, "type": "text", "text": {"body": reply}})
    return {"ok": True}
