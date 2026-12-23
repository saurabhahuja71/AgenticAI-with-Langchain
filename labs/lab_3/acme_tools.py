"""
acme_tools — the Acme Customer Care tools used by the care-agent in every lab
=============================================================================
Plain Python functions with type hints and docstrings. Lab 4 calls them from a hand-written ReAct loop,
Lab 5 turns them into function-calling tools, Lab 6 wraps them for LangChain and Oracle WayFlow, and
Labs 7-8 give them to a stateful, reliable agent.

  verify_customer(email, order_id)            POL-SEC §1 identity check
  get_customer(email)                          customer profile by email
  get_order(order_id)                          order, items, dates, days late
  list_customer_orders(customer_id, status)    a customer's orders
  track_shipment(tracking_number)              SwiftShip carrier REST API (may fail: that is the point)
  search_policies(query, k)                    the Customer Care policies, with citations
  calculator(expression)                       safe arithmetic
  check_refund_eligibility(order_id, reason)   deterministic policy check
  issue_refund(order_id, amount, reason, idempotency_key, approved_by)   WRITE — enforces POL-REF limits
  create_ticket(customer_id, subject, category, priority, order_id)      WRITE

Every tool returns text: JSON on success, or "CODE: message. Hint: ..." on failure — an error the model can read.
"""
import ast
import json
import math
import operator
import os
import re
import sqlite3
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Literal, Optional

HERE = Path(__file__).resolve().parent
DB = HERE / "acme.db"
KB_DIR = HERE / "kb"
TODAY = date.fromisoformat(os.getenv("ACME_TODAY", "2026-12-14"))
CARRIER_URL = os.getenv("CARRIER_API_URL", "http://127.0.0.1:8702")
CARRIER_KEY = os.getenv("CARRIER_API_KEY", "lab-carrier-key")
CARRIER_TIMEOUT_S = float(os.getenv("CARRIER_API_TIMEOUT_S", "3"))


def _con():
    if not DB.exists():                                   # first use in a fresh folder: create the sample data
        import runpy
        runpy.run_path(str(HERE / "seed_acme.py"))
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def _err(code, message, hint=None):
    return f"{code}: {message}" + (f" Hint: {hint}" if hint else "")


def _ok(obj):
    return json.dumps(obj, default=str)


ORDER_RE = re.compile(r"^AC-\d{4}$")
CUSTOMER_RE = re.compile(r"^CUS-\d{4}$")


# ── identity ─────────────────────────────────────────────────────────────────────────────
def verify_customer(email: str, order_id: str) -> str:
    """Check that an order belongs to the customer with this email address (policy POL-SEC §1).
    Use it before sharing any order details with a customer. Returns {"verified": true/false, "customer_id"}."""
    order_id = order_id.strip().upper()
    with _con() as con:
        row = con.execute("SELECT c.customer_id FROM customers c JOIN orders o ON o.customer_id = c.customer_id "
                          "WHERE lower(c.email) = lower(?) AND o.order_id = ?", (email.strip(), order_id)).fetchone()
    return _ok({"verified": bool(row), "customer_id": row["customer_id"] if row else None})


def get_customer(email: str) -> str:
    """Look up a customer profile by email address: customer_id, name, loyalty tier, country.
    Use it when the customer gives an email address but no customer id."""
    with _con() as con:
        row = con.execute("SELECT * FROM customers WHERE lower(email) = lower(?)", (email.strip(),)).fetchone()
    if not row:
        return _err("NOT_FOUND", f"No customer with email {email}.", "Ask the customer to confirm their email address.")
    return _ok(dict(row))


# ── orders ───────────────────────────────────────────────────────────────────────────────
def get_order(order_id: str) -> str:
    """Get one order by its order number (format AC-1042): status, items, total in USD, order date,
    promised delivery date, delivery date, tracking number and how many days late it is.
    Use it for any question about a specific order."""
    order_id = order_id.strip().upper()
    if not ORDER_RE.match(order_id):
        return _err("INVALID_ARGUMENT", f"'{order_id}' is not an order number.", "Order numbers look like AC-1042.")
    with _con() as con:
        o = con.execute("SELECT o.*, c.name AS customer_name FROM orders o JOIN customers c USING (customer_id) "
                        "WHERE order_id = ?", (order_id,)).fetchone()
        if not o:
            return _err("NOT_FOUND", f"Order {order_id} does not exist.", "Check the order number with the customer.")
        items = [dict(r) for r in con.execute(
            "SELECT i.sku, p.name, p.category, i.qty, i.unit_price FROM order_items i JOIN products p USING (sku) "
            "WHERE order_id = ?", (order_id,))]
    o = dict(o)
    promised = date.fromisoformat(o["promised_date"])
    end = date.fromisoformat(o["delivered_on"]) if o["delivered_on"] else TODAY
    o["days_late"] = max(0, (end - promised).days) if o["status"] in ("shipped", "delivered") else 0
    o["days_since_delivery"] = (TODAY - date.fromisoformat(o["delivered_on"])).days if o["delivered_on"] else None
    o["items"] = items
    return _ok(o)


def list_customer_orders(customer_id: str, status: Optional[str] = None) -> str:
    """List a customer's orders, newest first, optionally filtered by status
    (processing, shipped, delivered, cancelled). Returns order_id, status, ordered_on and total."""
    customer_id = customer_id.strip().upper()
    if not CUSTOMER_RE.match(customer_id):
        return _err("INVALID_ARGUMENT", f"'{customer_id}' is not a customer id.",
                    "Customer ids look like CUS-1001; use get_customer(email) to find one.")
    sql, args = "SELECT order_id, status, ordered_on, total FROM orders WHERE customer_id = ?", [customer_id]
    if status:
        sql, args = sql + " AND status = ?", args + [status]
    with _con() as con:
        rows = [dict(r) for r in con.execute(sql + " ORDER BY ordered_on DESC", args)]
    return _ok({"customer_id": customer_id, "orders": rows})


# ── carrier (external REST API) ─────────────────────────────────────────────────────────
def track_shipment(tracking_number: str) -> str:
    """Get live tracking from the carrier SwiftShip for a tracking number (format SW + 9 digits, found on the order):
    status (in_transit, in_transit_delayed, delivered, exception_lost), last scan, location, estimated delivery date."""
    import httpx
    tn = tracking_number.strip().upper()
    if not re.fullmatch(r"SW\d{9}", tn):
        return _err("INVALID_ARGUMENT", f"'{tracking_number}' is not a SwiftShip tracking number.",
                    "Get the tracking number from get_order first.")
    try:
        r = httpx.get(f"{CARRIER_URL}/v1/track/{tn}", headers={"X-API-Key": CARRIER_KEY}, timeout=CARRIER_TIMEOUT_S)
    except httpx.TimeoutException:
        return _err("TIMEOUT", f"The carrier did not answer within {CARRIER_TIMEOUT_S:g} s.",
                    "Retry later; do not guess the parcel's location (POL-SHP §4).")
    except httpx.HTTPError as e:
        return _err("CARRIER_UNAVAILABLE", f"Cannot reach the carrier API ({type(e).__name__}).",
                    "Tracking is unavailable; say so and do not guess (POL-SHP §4).")
    if r.status_code == 404:
        return _err("NOT_FOUND", f"The carrier has no parcel {tn}.")
    if r.status_code == 503:
        return _err("CARRIER_UNAVAILABLE", "The carrier API is temporarily unavailable (HTTP 503).",
                    "Retry once; if it still fails, tell the customer tracking is unavailable (POL-SHP §4).")
    if r.status_code != 200:
        return _err("CARRIER_ERROR", f"Carrier API returned HTTP {r.status_code}.")
    return _ok(r.json())


# ── knowledge: the Customer Care policies ────────────────────────────────────────────────
def policy_sections():
    """All policy sections as dicts: {"citation": "POL-RET §2", "policy", "title", "text"}."""
    out = []
    for f in sorted(KB_DIR.glob("*.md")):
        text = f.read_text()
        policy = re.match(r"# (\S+) (.*)", text).group(1)
        for m in re.finditer(r"^## (\d+)\. ([^\n]*)\n(.*?)(?=^## |\Z)", text, re.M | re.S):
            out.append({"citation": f"{policy} §{m.group(1)}", "policy": policy, "title": m.group(2).strip(),
                        "text": " ".join(m.group(3).split())})
    return out


_STOP = set("a an the of to for and or is are be in on at by with it this that what when how do does can i my we "
            "our you your if not no".split())


def _terms(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP]


def search_policies(query: str, k: int = 3) -> str:
    """Search Acme's Customer Care policies (returns, refunds and approval limits, shipping delays and compensation,
    warranty, customer data and identity). Returns the k best sections with a citation such as "POL-REF §2".
    Use it for any question about what Acme allows, and cite the citation in the answer."""
    secs = policy_sections()
    q = set(_terms(query))
    n = len(secs)
    df = {t: sum(t in set(_terms(s["title"] + " " + s["text"])) for s in secs) for t in q}
    scored = []
    for s in secs:
        words = _terms(s["title"] + " " + s["title"] + " " + s["text"])
        score = sum(words.count(t) * math.log(1 + n / (1 + df[t])) for t in q)
        if score > 0:
            scored.append((round(score, 2), s))
    scored.sort(key=lambda x: -x[0])
    if not scored:
        return _err("NO_MATCH", f"No policy section matches '{query}'.", "Rephrase with policy words: refund, return, warranty, late.")
    return _ok([{**s, "score": sc} for sc, s in scored[: max(1, min(int(k), 6))]])


# ── calculator ───────────────────────────────────────────────────────────────────────────
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {"min": min, "max": max, "round": round, "abs": abs}


def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression exactly, e.g. "min(0.10 * 249, 50)" or "(1499 - 200) / 2".
    Supports + - * / % **, parentheses, min, max, round, abs. Use it for every calculation instead of mental math."""
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
            return _FUNCS[node.func.id](*[ev(a) for a in node.args])
        raise ValueError(f"unsupported element {type(node).__name__}")
    try:
        value = ev(ast.parse(expression.replace("^", "**"), mode="eval"))
    except ZeroDivisionError:
        return _err("INVALID_ARGUMENT", "Division by zero.")
    except Exception as e:
        return _err("INVALID_ARGUMENT", f"Cannot evaluate '{expression}': {e}.", "Use numbers, + - * / and min/max/round.")
    return _ok({"expression": expression, "result": round(value, 6) if isinstance(value, float) else value})


# ── refunds and tickets ──────────────────────────────────────────────────────────────────
REFUND_AUTO_LIMIT, REFUND_SUPERVISOR_LIMIT = 200.0, 1000.0           # POL-REF §2


def check_refund_eligibility(order_id: str, reason: Literal["changed_mind", "damaged", "wrong_item", "late", "lost"]) -> str:
    """Deterministic policy check before any refund (POL-RET, POL-REF, POL-SHP). Returns whether the order is eligible,
    the maximum refund, and who must approve it (agent, supervisor or finance)."""
    text = get_order(order_id)
    if text.startswith(("NOT_FOUND", "INVALID")):
        return text
    o = json.loads(text)
    total, d = o["total"], o["days_since_delivery"]
    with _con() as con:
        prior = con.execute("SELECT COALESCE(SUM(amount),0) FROM refunds WHERE order_id = ? AND status='issued'",
                            (o["order_id"],)).fetchone()[0]
    eligible, rule, max_amount = False, "", 0.0
    if o["status"] == "cancelled":
        rule = "Cancelled orders are not charged; nothing to refund."
    elif reason == "changed_mind":
        eligible = o["status"] == "delivered" and d is not None and d <= 30
        rule, max_amount = "POL-RET §2: 30 days from delivery, any reason.", total if eligible else 0.0
    elif reason in ("damaged", "wrong_item"):
        eligible = o["status"] == "delivered" and d is not None and d <= 60
        rule, max_amount = "POL-RET §3: damaged or wrong items, 60 days.", total if eligible else 0.0
    elif reason == "late":
        eligible = o["days_late"] > 5
        rule, max_amount = "POL-SHP §2: >5 days late → 10% of total, max 50 USD.", round(min(0.10 * total, 50), 2) if eligible else 0.0
    elif reason == "lost":
        eligible = o["status"] == "shipped"
        rule, max_amount = "POL-SHP §3: lost parcel → replacement or full refund.", total if eligible else 0.0
    approver = ("agent" if max_amount <= REFUND_AUTO_LIMIT else "supervisor" if max_amount <= REFUND_SUPERVISOR_LIMIT
                else "finance")
    if prior > 0 and eligible:
        approver = "supervisor" if approver == "agent" else approver   # POL-REF §3: second refund on an order
    return _ok({"order_id": o["order_id"], "reason": reason, "eligible": eligible, "max_refund_usd": max_amount,
                "already_refunded_usd": prior, "approver": approver if eligible else None, "rule": rule})


def issue_refund(order_id: str, amount: float, reason: str, idempotency_key: str, approved_by: str = "agent") -> str:
    """WRITE ACTION — issue a refund to the original payment method. Enforces POL-REF: up to 200 USD by the agent;
    200-1,000 USD only with approved_by="supervisor"; above 1,000 USD never (escalate to finance with a ticket).
    idempotency_key makes a retried call safe: the same key never pays twice."""
    order_id = order_id.strip().upper()
    o = get_order(order_id)
    if o.startswith(("NOT_FOUND", "INVALID")):
        return o
    o = json.loads(o)
    if not reason or not reason.strip():
        return _err("INVALID_ARGUMENT", "A refund needs a reason (POL-REF §5).")
    if amount <= 0 or amount > o["total"]:
        return _err("INVALID_ARGUMENT", f"Amount {amount} must be > 0 and at most the order total {o['total']}.")
    with _con() as con:
        dup = con.execute("SELECT * FROM refunds WHERE idempotency_key = ?", (idempotency_key,)).fetchone()
        if dup:
            return _ok({**dict(dup), "note": "idempotent replay: this refund was already issued, nothing paid twice"})
        prior = con.execute("SELECT COUNT(*) FROM refunds WHERE order_id = ? AND status='issued'", (order_id,)).fetchone()[0]
        if amount > REFUND_SUPERVISOR_LIMIT:
            return _err("POLICY_VIOLATION", f"Refunds above {REFUND_SUPERVISOR_LIMIT:,.0f} USD cannot be issued by "
                        "Customer Care (POL-REF §2).", "Create a ticket with category finance instead.")
        if (amount > REFUND_AUTO_LIMIT or prior) and approved_by != "supervisor":
            why = "a second refund on this order (POL-REF §3)" if prior else f"refunds above {REFUND_AUTO_LIMIT:.0f} USD (POL-REF §2)"
            return _err("APPROVAL_REQUIRED", f"A supervisor must approve {why}.",
                        "Ask for supervisor approval, then call again with approved_by='supervisor'.")
        rid = f"RF-{uuid.uuid4().int % 9000 + 1000}"
        row = (rid, order_id, round(float(amount), 2), reason.strip(), "issued", approved_by, idempotency_key,
               datetime.now().isoformat(timespec="seconds"))
        con.execute("INSERT INTO refunds VALUES (?,?,?,?,?,?,?,?)", row)
    return _ok(dict(zip(["refund_id", "order_id", "amount", "reason", "status", "approved_by", "idempotency_key",
                         "created_at"], row)))


def create_ticket(customer_id: str, subject: str,
                  category: Literal["delivery", "return", "refund", "warranty", "finance", "other"],
                  priority: Literal["low", "normal", "high"] = "normal", order_id: Optional[str] = None) -> str:
    """WRITE ACTION — open a Customer Care ticket for follow-up by a person (escalations, warranty claims,
    refunds above the agent's limit). Returns the ticket id."""
    customer_id = customer_id.strip().upper()
    if not CUSTOMER_RE.match(customer_id):
        return _err("INVALID_ARGUMENT", f"'{customer_id}' is not a customer id.", "Customer ids look like CUS-1001.")
    tid = f"TK-{uuid.uuid4().int % 9000 + 1000}"
    with _con() as con:
        con.execute("INSERT INTO tickets VALUES (?,?,?,?,?,?,?,?)",
                    (tid, customer_id, order_id, category, priority, "open", subject.strip()[:200],
                     datetime.now().isoformat(timespec="seconds")))
    return _ok({"ticket_id": tid, "status": "open", "category": category, "priority": priority})


# ── catalogue helpers ────────────────────────────────────────────────────────────────────
TOOLS = [verify_customer, get_customer, get_order, list_customer_orders, track_shipment, search_policies,
         calculator, check_refund_eligibility, issue_refund, create_ticket]
TOOL_MAP = {f.__name__: f for f in TOOLS}
WRITE_TOOLS = {"issue_refund", "create_ticket"}
READ_ONLY = set(TOOL_MAP) - WRITE_TOOLS


def tool_schema(fn):
    """JSON Schema for a function's parameters, generated from its type hints (Pydantic)."""
    import inspect
    from pydantic import create_model
    fields = {}
    for name, p in inspect.signature(fn).parameters.items():
        default = ... if p.default is inspect.Parameter.empty else p.default
        fields[name] = (p.annotation, default)
    schema = create_model(fn.__name__, **fields).model_json_schema()
    schema.pop("title", None)
    for prop in schema.get("properties", {}).values():
        prop.pop("title", None)
    return schema


def openai_tool(fn):
    """A Chat Completions `tools` entry for a Python function: name, docstring, JSON Schema."""
    return {"type": "function", "function": {"name": fn.__name__, "description": " ".join(fn.__doc__.split()),
                                             "parameters": tool_schema(fn)}}


def call_tool(name, args):
    """Run a tool by name. Returns (ok, text). Never raises: errors come back as text the model can read."""
    fn = TOOL_MAP.get(name)
    if fn is None:
        return False, _err("UNKNOWN_TOOL", f"'{name}' is not a tool of this agent.", f"Available: {', '.join(TOOL_MAP)}.")
    try:
        text = fn(**(args or {}))
    except TypeError as e:
        return False, _err("INVALID_ARGUMENT", f"Bad arguments for {name}: {e}.")
    except Exception as e:                                             # a bug or an outage — still a result
        return False, _err("TOOL_ERROR", f"{type(e).__name__}: {e}")
    return not re.match(r"^[A-Z_]{4,}: ", text), text
