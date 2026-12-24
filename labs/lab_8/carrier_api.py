"""
SwiftShip Tracking API — a small REST service that stands in for an external carrier API
=======================================================================================
  GET  /health
  GET  /v1/track/{tracking_number}     status, last scan, location, estimated delivery, scan history
  POST /admin/faults                   {"latency_ms", "failure_rate", "outage"}  change fault injection at run time

Every /v1 call needs the header  X-API-Key: <CARRIER_API_KEY>.
Fault injection for Labs 4, 5 and 8:  CARRIER_API_LATENCY_MS (extra delay), CARRIER_API_FAILURE_RATE (0-1, returns 503),
CARRIER_API_OUTAGE (1 = every call returns 503), CARRIER_API_SEED (repeatable failures).
Run:  python carrier_api.py            (port CARRIER_API_PORT, default 8702)
"""
import json
import os
import random
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.getenv("CARRIER_API_PORT", "8702"))
API_KEY = os.getenv("CARRIER_API_KEY", "lab-carrier-key")
FAULTS = {"latency_ms": int(os.getenv("CARRIER_API_LATENCY_MS", "80")),
          "failure_rate": float(os.getenv("CARRIER_API_FAILURE_RATE", "0")),
          "outage": os.getenv("CARRIER_API_OUTAGE", "0") == "1"}
if os.getenv("CARRIER_API_SEED"):                        # repeatable fault injection
    random.seed(int(os.getenv("CARRIER_API_SEED")))

TRACKING = {
    "SW100200301": {"status": "delivered", "location": "Bengaluru, IN", "last_scan": "2026-10-08T14:12", "eta": None,
                    "history": ["2026-10-03 picked up", "2026-10-06 in transit", "2026-10-08 delivered"]},
    "SW100200302": {"status": "delivered", "location": "Lyon, FR", "last_scan": "2026-11-26T11:40", "eta": None,
                    "history": ["2026-11-21 picked up", "2026-11-24 in transit", "2026-11-26 delivered"]},
    "SW100200303": {"status": "in_transit_delayed", "location": "Mumbai hub, IN", "last_scan": "2026-12-12T08:05",
                    "eta": "2026-12-16", "delay_reason": "Held at hub: severe weather",
                    "history": ["2026-11-29 picked up", "2026-12-03 arrived Mumbai hub",
                                "2026-12-12 held at hub: severe weather"]},
    "SW100200304": {"status": "delivered", "location": "Leeds, GB", "last_scan": "2026-12-01T16:20", "eta": None,
                    "history": ["2026-11-26 picked up", "2026-11-29 in transit", "2026-12-01 delivered"]},
    "SW100200305": {"status": "delivered", "location": "Singapore, SG", "last_scan": "2026-12-07T10:02", "eta": None,
                    "history": ["2026-12-02 picked up", "2026-12-05 in transit", "2026-12-07 delivered"]},
    "SW100200306": {"status": "delivered", "location": "Munich, DE", "last_scan": "2026-09-24T09:15", "eta": None,
                    "history": ["2026-09-19 picked up", "2026-09-22 in transit", "2026-09-24 delivered"]},
    "SW100200307": {"status": "exception_lost", "location": "Nuremberg depot, DE", "last_scan": "2026-11-29T22:47",
                    "eta": None, "history": ["2026-11-21 picked up", "2026-11-29 arrived Nuremberg depot",
                                             "2026-12-09 investigation closed: parcel lost"]},
    "SW100200308": {"status": "in_transit", "location": "Manchester hub, GB", "last_scan": "2026-12-13T19:30",
                    "eta": "2026-12-16", "history": ["2026-12-10 picked up", "2026-12-13 arrived Manchester hub"]},
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):                       # keep the console quiet
        pass

    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _guard(self):
        if self.headers.get("X-API-Key") != API_KEY:
            self._send(401, {"error": "invalid or missing X-API-Key"})
            return False
        time.sleep(FAULTS["latency_ms"] / 1000)
        if FAULTS["outage"] or random.random() < FAULTS["failure_rate"]:
            self._send(503, {"error": "service temporarily unavailable"})
            return False
        return True

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"status": "ok", "faults": FAULTS})
        m = re.fullmatch(r"/v1/track/([A-Za-z0-9]+)", self.path)
        if not m:
            return self._send(404, {"error": "not found"})
        if not self._guard():
            return
        tn = m.group(1).upper()
        if tn not in TRACKING:
            return self._send(404, {"error": f"unknown tracking number {tn}"})
        return self._send(200, {"tracking_number": tn, "carrier": "SwiftShip", **TRACKING[tn]})

    def do_POST(self):
        if self.path != "/admin/faults":
            return self._send(404, {"error": "not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"error": "body must be JSON"})
        for k in ("latency_ms", "failure_rate", "outage"):
            if k in body:
                FAULTS[k] = type(FAULTS[k])(body[k])
        return self._send(200, {"faults": FAULTS})


if __name__ == "__main__":
    print(f"SwiftShip Tracking API on http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
