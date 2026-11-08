"""The link between this AxonDrive and AxonFleet, so a bench or a robot is found, imported and tracked without typing anything.

Three parts, all standard library, all optional (nothing here is needed to drive a motor):
  beacon    every BEACON_S seconds a UDP broadcast on the LAN: who I am (robot id, type), what I run (configuration, hash), where to reach me
  endpoint  a small HTTP server: GET /axondrive/info and /config (what I run), POST /axondrive/config (the fleet sends a configuration:
            written to systems/<name>.json), POST /axondrive/key (the fleet hands me my key, once: the first key is kept, a second is refused)
  reporter  with a key: every REPORT_S seconds POST what I run to the fleet (the same report the stand-alone agent makes)
The robot id is the hostname unless fleet.json next to axondrive_settings.json says otherwise. The hash is AxonFleet's payload hash: SHA-256 of
the canonical JSON of {"format": "axondrive.system/1", "system": <the file>}.
"""
import hashlib
import json
import os
import socket
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FORMAT = "axondrive.system/1"
BEACON_PORT, ENDPOINT_PORT = 8471, 8472
BEACON_S, REPORT_S = 3.0, 5.0


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def payload_of(system: dict) -> dict:
    return {"format": FORMAT, "system": system}


def payload_hash(system: dict) -> str:
    return hashlib.sha256(canonical(payload_of(system)).encode("utf-8")).hexdigest()


class FleetFile:
    """fleet.json: this robot's id, type, and the key and fleet URL once imported."""
    def __init__(self, path):
        self.path = path
        self.data = {}
        if os.path.exists(path):
            try:
                self.data = json.load(open(path, encoding="utf-8"))
            except (OSError, ValueError):
                self.data = {}

    def save(self):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        json.dump(self.data, open(self.path, "w", encoding="utf-8"), indent=2)

    def get(self, k, d=None):
        return self.data.get(k, d)


class FleetLink:
    def __init__(self, app, settings_path, enabled=True, beacon_port=BEACON_PORT, endpoint_port=ENDPOINT_PORT, beacon_target="255.255.255.255",
                 simulate=False):
        """app: the application (reads .syscfg; its log()); settings_path: axondrive_settings.json, fleet.json goes beside it."""
        self.app, self.enabled, self.sim = app, enabled, simulate
        self.file = FleetFile(os.path.join(os.path.dirname(settings_path), "fleet.json"))
        self.beacon_port, self.beacon_target = beacon_port, beacon_target
        self.robot_id = self.file.get("robot_id") or (("sim-" if simulate else "") + socket.gethostname().split(".")[0])
        self.server = None
        self.port = endpoint_port
        self._stop = threading.Event()
        self.last_report = None
        self.pushed = []                                     # (name, path) of configurations the fleet sent, newest last

    # ---------------------------------------------------------------- what I run
    def system(self):
        try:
            return self.app.syscfg.to_dict()
        except Exception:
            return {"version": 1, "motors": [], "couplings": {}}

    def info(self):
        cfg = self.app.syscfg
        sysd = self.system()
        return {"id": self.robot_id, "type": str(getattr(cfg, "robot", "") or "unknown"), "config": os.path.splitext(os.path.basename(getattr(cfg, "path", "") or ""))[0],
                "hash": payload_hash(sysd), "motors": len(sysd.get("motors", [])), "port": self.port, "simulator": bool(self.sim),
                "imported": bool(self.file.get("key")), "fleet": self.file.get("fleet_url", ""), "axondrive": _version()}

    # ---------------------------------------------------------------- start / stop
    def start(self):
        if not self.enabled:
            return
        try:
            self.server = ThreadingHTTPServer(("0.0.0.0", self.port), _handler(self))
            self.port = self.server.server_address[1]
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
        except OSError as e:
            self._log("fleet link: the endpoint could not listen on port %d (%s); another AxonDrive may be running" % (self.port, e))
            self.server = None
        threading.Thread(target=self._beacon_loop, daemon=True).start()
        threading.Thread(target=self._report_loop, daemon=True).start()
        self._log("fleet link: announcing as %s on the LAN (UDP %d), endpoint on port %d" % (self.robot_id, self.beacon_port, self.port))

    def stop(self):
        self._stop.set()
        if self.server:
            self.server.shutdown()

    def _log(self, msg):
        try:
            self.app.log(msg)
        except Exception:
            pass

    # ---------------------------------------------------------------- beacon and report
    def beacon_bytes(self):
        return json.dumps(dict(self.info(), beacon=1)).encode("utf-8")

    def send_beacon(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.sendto(self.beacon_bytes(), (self.beacon_target, self.beacon_port))
        finally:
            s.close()

    def _beacon_loop(self):
        while not self._stop.wait(BEACON_S):
            try:
                self.send_beacon()
            except OSError:
                pass

    def report_once(self):
        url, key = self.file.get("fleet_url"), self.file.get("key")
        if not (url and key):
            return None
        i = self.info()
        try:
            act = self.app.fleet_activity()
        except Exception:
            act = {}
        body = {"robot": self.robot_id, "key": key, "version": self.file.get("assigned_version"), "hash": i["hash"], "drift": [], "status": "ok", "activity": act}
        req = urllib.request.Request(url.rstrip("/") + "/api/robot/report", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            self.last_report = json.loads(r.read().decode())
        return self.last_report

    def _report_loop(self):
        while not self._stop.wait(REPORT_S):
            try:
                self.report_once()
            except Exception:
                pass

    # ---------------------------------------------------------------- what the fleet may do to me
    def accept_key(self, key, fleet_url, robot_id=None):
        if self.file.get("key") and self.file.get("key") != key:
            return False, "this AxonDrive already belongs to a fleet; remove fleet.json to re-import it"
        self.file.data.update({"key": key, "fleet_url": fleet_url, "robot_id": robot_id or self.robot_id, "imported": time.strftime("%Y-%m-%d %H:%M:%S")})
        self.file.save()
        self.robot_id = self.file.data["robot_id"]
        self._log("fleet link: imported into the fleet at %s as %s" % (fleet_url, self.robot_id))
        return True, "imported"

    def accept_config(self, key, name, payload, version=None):
        if not key or key != self.file.get("key"):
            return False, "wrong key"
        if payload.get("format") != FORMAT or "motors" not in payload.get("system", {}):
            return False, "not an AxonDrive system payload"
        from .syscfg import SYSCFG_DIR
        name = os.path.basename(str(name or "fleet")).replace(" ", "_")
        if not name.endswith(".json"):
            name += ".json"
        path = os.path.join(SYSCFG_DIR, name)
        os.makedirs(SYSCFG_DIR, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload["system"], fh, indent=2)
        os.replace(tmp, path)
        self.file.data["assigned_version"] = version; self.file.data["assigned_hash"] = payload_hash(payload["system"]); self.file.save()
        self.pushed.append((name, path))
        self._log("fleet link: the fleet sent %s (%s); load it from the Robots page (Load file ...) or restart to use it" % (name, version or "no version id"))
        try:
            self.app.after(0, lambda: self.app.fleet_config_arrived(name, path))
        except Exception:
            pass
        return True, {"path": path, "hash": self.file.data["assigned_hash"]}


def _version():
    try:
        from . import __version__
        return __version__
    except Exception:
        return "?"


def _handler(link):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj):
            data = json.dumps(obj).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(data))); self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/axondrive/info":
                return self._send(200, link.info())
            if self.path == "/axondrive/config":
                return self._send(200, {"name": link.info()["config"], "payload": payload_of(link.system())})
            self._send(404, {"error": "not found"})

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n).decode() or "{}")
            except ValueError:
                return self._send(400, {"error": "bad json"})
            if self.path == "/axondrive/key":
                ok, msg = link.accept_key(body.get("key", ""), body.get("fleet_url", ""), body.get("robot"))
                return self._send(200 if ok else 409, {"ok": ok, "message": msg, "id": link.robot_id})
            if self.path == "/axondrive/config":
                ok, r = link.accept_config(body.get("key"), body.get("name"), body.get("payload", {}), body.get("version"))
                return self._send(200 if ok else 403, {"ok": ok, "result" if ok else "error": r})
            self._send(404, {"error": "not found"})
    return H
