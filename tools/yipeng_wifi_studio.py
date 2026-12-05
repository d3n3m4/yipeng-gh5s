#!/usr/bin/env python3
"""
Yi Peng Wireless Studio (`yipeng_wifi_studio.py`) — Zero-Flash 5 GHz Wi-Fi Companion for Lumix DC-GH5S.

Connect your laptop, Raspberry Pi, or desktop to the GH5S 5 GHz Wi-Fi AP (192.168.54.1), run:
    python3 tools/yipeng_wifi_studio.py
and open http://127.0.0.1:8085 (or your host LAN IP from iPhone / iPad Safari).

Features:
  - Calm, rate-limited Panasonic `/cam.cgi` + UPnP handshake (single lock, >=140 ms spacing so the
    camera's embedded HTTP task never stalls).
  - Live UDP 49152 MJPEG viewfinder relay (`/stream.mjpg`) with automatic SOI..EOI extraction.
  - Instant switching of Yi Peng Hardware 3D Film Simulations (`Portra 400`, `Fuji Classic Chrome`,
    `Kodachrome 64`, `CineStill 800T`, `V-Log L`, `Like709`, `HLG`, `L.Monochrome D`), Dual Native
    ISO (`400` / `2500`), White Balance, Video REC, AF, and Handheld Multi-Frame Super-Res RAW bursts.
  - Automatic Phase-3 `yipeng.cgi` upgrade detection: if `wifi_web/yipeng.cgi` is present on the
    camera (`http://192.168.54.1/yipeng.cgi`), unlocks direct `/dev/mem` control of all 9 LUT banks
    (`Fuji Eterna`, `Classic Neg`, `Nostalgic Neg`, `Kodak 2383`, wireless `.YP3` LUT upload),
    False Color (`Rec.709` / `V-Log L`), Cinema Cropmasks, and live Spot IRE % telemetry!
  - `--demo` mode for offline UI preview and `--self-test` for automated CI verification.
"""
from __future__ import annotations

import argparse
import http.client
import json
import re
import socket
import struct
import sys
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.cube_to_yp3 import YP3_TOTAL_LEN, verify_yp3_bytes

DEFAULT_CAM_IP = "192.168.54.1"
DEFAULT_UDP_PORT = 49152
DEFAULT_HTTP_PORT = 8085
FALLBACK_LUMIX_UDN = "4D454930-0100-1000-8001-020A00000000"

# Valid minimal 1x1 dark-carbon baseline JPEG frame used before first UDP frame arrives / in self-test
PLACEHOLDER_JPEG = bytes.fromhex(
    "ffd8ffe000104a46494600010101004800480000ffdb00430008060607060508"
    "0707070909080a0c140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c20242e2720"
    "222c231c1c2837292c30313434341f27393d38323c2e333432ffc0000b080001"
    "000101011100ffc40014000100000000000000000000000000000008ffc40014"
    "100100000000000000000000000000000000ffda0008010100003f007f00ffd9"
)

PHOTO_STYLE_MAP: dict[str, str] = {
    "portra400":       "portrait",      # Slot 27 (Portra 400 or routed Yi Peng bank 0..8)
    "classic_chrome":  "scenery",       # Slot 28 (Fuji Classic Chrome)
    "kodachrome64":    "vivid",         # Slot 29 (Kodak Kodachrome 64)
    "cinestill800t":   "cinelike_v",    # Slot 30 (CineStill 800T)
    "cinelike_d":      "cinelike_d",
    "v_log_l":         "v_log_l",
    "like709":         "like709",
    "hlg":             "hlg",
    "l_monochrome_d":  "l_monochrome_d",
    "monochrome":      "monochrome",
    "natural":         "natural",
    "standard":        "standard",
}


def extract_jpeg_from_packet(pkt: bytes) -> bytes | None:
    """
    Extract embedded JPEG frame (`FF D8 ... FF D9`) from a Panasonic GH5S UDP 49152 datagram.
    GH5S prepends a variable-length (~132..180 B) telemetry header before `FF D8 FF E0/DB`.
    """
    soi = pkt.find(b"\xff\xd8")
    if soi < 0:
        return None
    eoi = pkt.rfind(b"\xff\xd9", soi + 2)
    if eoi < 0:
        return None
    return pkt[soi : eoi + 2]


def parse_cam_xml_state(xml_bytes: bytes) -> dict[str, str]:
    """Parse Panasonic `/cam.cgi?mode=getstate` XML payload into a flat dict."""
    out: dict[str, str] = {}
    try:
        root = ET.fromstring(xml_bytes.decode("utf-8", errors="replace"))
        for elem in root.iter():
            if elem.tag and elem.text and elem.text.strip():
                out[elem.tag.strip()] = elem.text.strip()
    except ET.ParseError:
        text = xml_bytes.decode("utf-8", errors="replace").strip()
        out["raw"] = text[:200]
    return out


class GH5SWirelessBridge:
    """Rate-limited, thread-safe controller for Lumix DC-GH5S Wi-Fi (`/cam.cgi` + UDP 49152 + optional `yipeng.cgi`)."""

    def __init__(self, cam_ip: str = DEFAULT_CAM_IP, udp_port: int = DEFAULT_UDP_PORT, demo: bool = False) -> None:
        self.cam_ip = cam_ip
        self.udp_port = udp_port
        self.demo = demo

        self._http_lock = threading.Lock()
        self._last_req_ts = 0.0
        self._min_gap_sec = 0.14  # Calm >=140 ms spacing prevents GH5S HTTP server congestion

        self._frame_lock = threading.Condition()
        self._latest_jpeg: bytes = PLACEHOLDER_JPEG
        self._frame_seq: int = 0
        self._fps: float = 0.0

        self.connected: bool = demo
        self.has_native_cgi: bool = demo
        self.udn: str = FALLBACK_LUMIX_UDN
        self.state: dict[str, object] = {
            "connected": demo,
            "demo": demo,
            "native_cgi": demo,
            "cam_ip": cam_ip,
            "style": "portra400",
            "film_bank": 0,
            "iso": "400",
            "wb": "daylight",
            "rec": False,
            "false_color": 0,
            "cropmask": 0,
            "spot_ire": 42,
            "sd_lut_name": "Fuji Eterna" if demo else "Identity",
            "batt": "3/3",
            "cammode": "rec",
            "last_msg": "Demo Studio Ready" if demo else "Waiting for GH5S at " + cam_ip,
        }
        self._stop_evt = threading.Event()

    def start_background_workers(self) -> None:
        if self.demo:
            threading.Thread(target=self._demo_loop, daemon=True).start()
            return
        threading.Thread(target=self._udp_receiver_loop, daemon=True).start()
        threading.Thread(target=self._keepalive_loop, daemon=True).start()

    def stop(self) -> None:
        self._stop_evt.set()

    # ------------------------------------------------------------------
    # Calm Camera HTTP Transport
    # ------------------------------------------------------------------
    def _cam_http(self, path: str, method: str = "GET", body: bytes | None = None, timeout: float = 2.5) -> tuple[int, bytes]:
        with self._http_lock:
            elapsed = time.monotonic() - self._last_req_ts
            if elapsed < self._min_gap_sec:
                time.sleep(self._min_gap_sec - elapsed)
            conn = http.client.HTTPConnection(self.cam_ip, 80, timeout=timeout)
            try:
                headers = {"User-Agent": "Panasonic Image App / YiPengStudio 3.2"}
                if body is not None:
                    headers["Content-Length"] = str(len(body))
                    headers["Content-Type"] = "application/octet-stream"
                conn.request(method, path, body=body, headers=headers)
                resp = conn.getresponse()
                data = resp.read()
                return resp.status, data
            finally:
                self._last_req_ts = time.monotonic()
                conn.close()

    def _discover_udn(self) -> str:
        try:
            conn = http.client.HTTPConnection(self.cam_ip, 60606, timeout=1.5)
            conn.request("GET", "/Server0/ddd")
            xml_txt = conn.getresponse().read().decode("utf-8", errors="replace")
            conn.close()
            m = re.search(r"uuid:([0-9A-Fa-f-]+)", xml_txt)
            if m:
                return m.group(1)
        except OSError:
            pass
        return FALLBACK_LUMIX_UDN

    def connect_camera(self) -> bool:
        if self.demo:
            return True
        try:
            self.udn = self._discover_udn()
            for _ in range(4):
                code, raw = self._cam_http(
                    f"/cam.cgi?mode=accctrl&type=req_acc&value={self.udn}&value2=YiPengStudio"
                )
                txt = raw.decode("utf-8", errors="replace").strip()
                if code == 200 and ("ok" in txt.lower()):
                    break
                self.state["last_msg"] = f"Tap 'Yes' on GH5S LCD to pair ({txt[:36]})"
                time.sleep(1.0)

            self._cam_http("/cam.cgi?mode=setsetting&type=device_name&value=YiPengStudio")
            self._cam_http("/cam.cgi?mode=camcmd&value=recmode")
            self._cam_http(f"/cam.cgi?mode=startstream&value={self.udp_port}")

            # Probe optional Phase-3 native `/yipeng.cgi` on rootfs1
            try:
                c2, r2 = self._cam_http("/yipeng.cgi?op=status", timeout=1.0)
                if c2 == 200 and b'"magic"' in r2:
                    self.has_native_cgi = True
                    self.state["native_cgi"] = True
                    self._merge_native_status(r2)
            except OSError:
                self.has_native_cgi = False

            self.connected = True
            self.state["connected"] = True
            self.state["last_msg"] = (
                "Connected to GH5S (Native /dev/mem CGI + LiveView)"
                if self.has_native_cgi
                else f"Connected to GH5S ({self.cam_ip} UDP:{self.udp_port})"
            )
            return True
        except OSError as exc:
            self.connected = False
            self.state["connected"] = False
            self.state["last_msg"] = f"Offline ({exc.__class__.__name__}) — join GH5S 5GHz AP ({self.cam_ip})"
            return False

    def _merge_native_status(self, raw_json: bytes) -> None:
        try:
            d = json.loads(raw_json.decode("utf-8", errors="replace"))
            for k in ("spot_ire", "false_color", "cropmask", "film_bank", "sd_lut_name"):
                if k in d:
                    self.state[k] = d[k]
        except ValueError:
            pass

    # ------------------------------------------------------------------
    # UDP 49152 LiveView Receiver & Calm Keepalive
    # ------------------------------------------------------------------
    def _udp_receiver_loop(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 524288)
        except OSError:
            pass
        sock.bind(("0.0.0.0", self.udp_port))
        sock.settimeout(1.0)

        t_window = time.monotonic()
        frames_in_window = 0
        frag_buf = bytearray()

        while not self._stop_evt.is_set():
            try:
                pkt, _ = sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break

            jpg = extract_jpeg_from_packet(pkt)
            if jpg is None:
                # Reassembly fallback if a large VGA JPEG spans 2 UDP datagrams
                soi = pkt.find(b"\xff\xd8")
                if soi >= 0:
                    frag_buf = bytearray(pkt[soi:])
                elif frag_buf and len(frag_buf) < 262144:
                    frag_buf.extend(pkt)
                    eoi = frag_buf.rfind(b"\xff\xd9")
                    if eoi >= 0:
                        jpg = bytes(frag_buf[: eoi + 2])
                        frag_buf.clear()

            if jpg is not None:
                frames_in_window += 1
                now = time.monotonic()
                if now - t_window >= 1.0:
                    self._fps = round(frames_in_window / (now - t_window), 1)
                    frames_in_window = 0
                    t_window = now
                with self._frame_lock:
                    self._latest_jpeg = jpg
                    self._frame_seq += 1
                    self._frame_lock.notify_all()
        sock.close()

    def _keepalive_loop(self) -> None:
        while not self._stop_evt.is_set():
            if not self.connected:
                self.connect_camera()
                time.sleep(3.0)
                continue
            try:
                code, raw = self._cam_http("/cam.cgi?mode=getstate")
                if code == 200:
                    st = parse_cam_xml_state(raw)
                    if "batt" in st:
                        self.state["batt"] = st["batt"]
                    if "cammode" in st:
                        self.state["cammode"] = st["cammode"]
                    if "rec" in st:
                        self.state["rec"] = st["rec"].lower() in ("on", "1", "true")
                if self.has_native_cgi:
                    c2, r2 = self._cam_http("/yipeng.cgi?op=status", timeout=1.0)
                    if c2 == 200:
                        self._merge_native_status(r2)
            except OSError:
                self.connected = False
                self.state["connected"] = False
            time.sleep(6.0)

    def _demo_loop(self) -> None:
        tick = 0
        while not self._stop_evt.is_set():
            tick += 1
            self.state["spot_ire"] = 42 + int(8 * ((tick % 12) - 6) / 6)
            self._fps = 30.0
            with self._frame_lock:
                self._frame_seq += 1
                self._frame_lock.notify_all()
            time.sleep(0.25)

    def wait_next_jpeg(self, last_seq: int, timeout: float = 1.0) -> tuple[int, bytes]:
        with self._frame_lock:
            if self._frame_seq == last_seq:
                self._frame_lock.wait(timeout=timeout)
            return self._frame_seq, self._latest_jpeg

    # ------------------------------------------------------------------
    # High-Level Studio Actions
    # ------------------------------------------------------------------
    def _cam_req_ok(self, path: str) -> bytes:
        code, body = self._cam_http(path)
        if code != 200:
            raise OSError(f"Camera HTTP {code} on {path}")
        low = body.lower()
        if b"<result>err" in low or b"\"ok\":false" in low or low.startswith(b"err"):
            raise OSError(f"Camera rejected {path}: {body[:80].decode('ascii', errors='replace')}")
        return body

    def execute_action(self, payload: dict[str, object]) -> dict[str, object]:
        act = str(payload.get("action", ""))
        val = str(payload.get("value", ""))

        if self.demo:
            return self._execute_demo_action(act, val, payload)

        if not self.connected and not self.connect_camera():
            return {"ok": False, "error": str(self.state["last_msg"]), "state": self.get_public_state()}

        try:
            if act == "set_style":
                cam_style = PHOTO_STYLE_MAP.get(val, "portrait")
                self._cam_req_ok(f"/cam.cgi?mode=setsetting&type=colormode&value={cam_style}")
                if "bank" in payload and self.has_native_cgi:
                    b_id = int(payload["bank"])
                    self._cam_req_ok(f"/yipeng.cgi?op=set_bank&val={b_id}")
                    self.state["film_bank"] = b_id
                self.state["style"] = val
                self.state["last_msg"] = f"Film / Style -> {val}"

            elif act == "set_iso":
                self._cam_req_ok(f"/cam.cgi?mode=setsetting&type=iso&value={urllib.parse.quote(val)}")
                self.state["iso"] = val
                self.state["last_msg"] = f"ISO -> {val}"

            elif act == "set_wb":
                self._cam_req_ok(f"/cam.cgi?mode=setsetting&type=whitebalance&value={urllib.parse.quote(val)}")
                self.state["wb"] = val
                self.state["last_msg"] = f"White Balance -> {val}"

            elif act == "toggle_rec":
                want = not bool(self.state.get("rec", False))
                cmd = "video_recstart" if want else "video_recstop"
                self._cam_req_ok(f"/cam.cgi?mode=camcmd&value={cmd}")
                self.state["rec"] = want
                self.state["last_msg"] = "RECORDING STARTED" if want else "Recording stopped"

            elif act == "capture":
                self._cam_req_ok("/cam.cgi?mode=camcmd&value=capture")
                self.state["last_msg"] = "Captured still frame"

            elif act == "oneshot_af":
                self._cam_req_ok("/cam.cgi?mode=camcmd&value=oneshot_af")
                self.state["last_msg"] = "Triggered One-Shot AF"

            elif act == "super_res_burst":
                count = max(2, min(8, int(val or "4")))
                for i in range(count):
                    self._cam_req_ok("/cam.cgi?mode=camcmd&value=capture")
                    time.sleep(0.32)
                self.state["last_msg"] = f"Captured {count}x Handheld Super-Res RAW stack!"

            elif act in ("set_fc", "set_mask", "set_bank") and self.has_native_cgi:
                iv = int(val)
                self._cam_req_ok(f"/yipeng.cgi?op={act}&val={iv}")
                key = {"set_fc": "false_color", "set_mask": "cropmask", "set_bank": "film_bank"}[act]
                self.state[key] = iv
                self.state["last_msg"] = f"Native {key} -> {iv}"

            elif act == "reconnect":
                if not self.connect_camera():
                    return {"ok": False, "error": str(self.state["last_msg"]), "state": self.get_public_state()}

            else:
                return {"ok": False, "error": f"Unsupported action or requires Phase-3 yipeng.cgi: {act}", "state": self.get_public_state()}

            return {"ok": True, "state": self.get_public_state()}
        except (OSError, ValueError) as exc:
            self.state["last_msg"] = str(exc)
            return {"ok": False, "error": str(exc), "state": self.get_public_state()}

    def _execute_demo_action(self, act: str, val: str, payload: dict[str, object]) -> dict[str, object]:
        if act == "set_style":
            self.state["style"] = val
            if "bank" in payload:
                self.state["film_bank"] = int(payload["bank"])
        elif act == "set_iso":
            self.state["iso"] = val
        elif act == "set_wb":
            self.state["wb"] = val
        elif act == "toggle_rec":
            self.state["rec"] = not bool(self.state["rec"])
        elif act == "set_fc":
            self.state["false_color"] = int(val)
        elif act == "set_mask":
            self.state["cropmask"] = int(val)
        elif act == "set_bank":
            self.state["film_bank"] = int(val)
        elif act == "super_res_burst":
            self.state["last_msg"] = f"[Demo] Triggered {val}x Handheld Super-Res RAW burst"
            return {"ok": True, "state": self.get_public_state()}
        self.state["last_msg"] = f"[Demo] {act} = {val}"
        return {"ok": True, "state": self.get_public_state()}

    def upload_yp3_lut(self, yp3_bytes: bytes) -> dict[str, object]:
        label, crc = verify_yp3_bytes(yp3_bytes)
        if self.demo:
            self.state["sd_lut_name"] = label
            self.state["film_bank"] = 8
            self.state["style"] = "portra400"
            self.state["last_msg"] = f"[Demo] Hot-loaded .YP3 LUT '{label}' (CRC 0x{crc:08x})"
            return {"ok": True, "label": label, "state": self.get_public_state()}
        if not self.has_native_cgi:
            return {
                "ok": False,
                "error": f"Verified '{label}' (CRC 0x{crc:08x}). Copy as LUT1.YP3 to SD card (or install wifi_web/yipeng.cgi for wireless RAM push).",
                "state": self.get_public_state(),
            }
        code, raw = self._cam_http("/yipeng.cgi?op=upload_yp3", method="POST", body=yp3_bytes, timeout=4.0)
        if code == 200:
            self._cam_http("/cam.cgi?mode=setsetting&type=colormode&value=portrait")
            self.state["sd_lut_name"] = label
            self.state["film_bank"] = 8
            self.state["style"] = "portra400"
            self.state["last_msg"] = f"Hot-loaded wireless .YP3 LUT '{label}'!"
            return {"ok": True, "label": label, "state": self.get_public_state()}
        return {"ok": False, "error": f"CGI HTTP {code}: {raw[:80]!r}", "state": self.get_public_state()}

    def get_public_state(self) -> dict[str, object]:
        d = dict(self.state)
        d["fps"] = self._fps
        return d


STUDIO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Yi Peng OS v4.1 — Wireless Director Studio</title>
<style>
:root {
  --bg:#0a0a0a; --card:#121212; --line:#2e2e2e; --txt:#f2f2f2; --dim:#8e8e8e;
  --amber:#f59e0b; --rose:#fb7185; --cyan:#38bdf8; --green:#22c55e; --red:#ef4444;
}
* { box-sizing:border-box; margin:0; padding:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; }
body { background:var(--bg); color:var(--txt); padding:12px; max-width:1040px; margin:0 auto; }
header { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:8px; padding:10px 14px; background:var(--card); border:1px solid var(--line); border-radius:8px; margin-bottom:12px; }
.brand { font-weight:700; letter-spacing:.04em; font-size:15px; }
.brand span { color:var(--amber); }
.pills { display:flex; gap:8px; flex-wrap:wrap; font-size:12px; font-family:ui-monospace,monospace; }
.pill { padding:4px 8px; border-radius:6px; background:#1b1b1b; border:1px solid var(--line); }
.pill.ok { border-color:var(--green); color:var(--green); }
.pill.clip { background:var(--red); color:#fff; border-color:var(--red); font-weight:700; }
.grid { display:grid; grid-template-columns:1.38fr 1fr; gap:12px; }
@media (max-width:780px) { .grid { grid-template-columns:1fr; } }
.panel { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:12px; }
.vf-wrap { position:relative; aspect-ratio:3/2; max-height:420px; background:#050505; border-radius:6px; overflow:hidden; display:flex; align-items:center; justify-content:center; border:1px solid var(--line); }
.vf-wrap img { width:100%; height:100%; object-fit:contain; }
.vf-hud { position:absolute; left:10px; bottom:10px; right:10px; display:flex; justify-content:space-between; pointer-events:none; font-size:12px; font-family:ui-monospace,monospace; text-shadow:0 1px 3px #000; }
.scope-grid { display:grid; grid-template-columns:1.45fr 1fr; gap:8px; margin-top:10px; }
@media (max-width:520px) { .scope-grid { grid-template-columns:1fr; } }
.scope-box { background:#080808; border:1px solid var(--line); border-radius:6px; padding:6px; }
.scope-hdr { display:flex; justify-content:space-between; font-size:11px; font-family:ui-monospace,monospace; color:var(--dim); margin-bottom:4px; }
.scope-hdr b { color:var(--cyan); font-weight:600; }
.scope-box canvas { width:100%; height:108px; display:block; background:#060606; border-radius:4px; }
h3 { font-size:11px; text-transform:uppercase; letter-spacing:.08em; color:var(--dim); margin:11px 0 6px; }
h3:first-child { margin-top:0; }
.btns { display:grid; grid-template-columns:repeat(auto-fill,minmax(126px,1fr)); gap:6px; }
button { background:#1c1c1c; color:var(--txt); border:1px solid var(--line); border-radius:6px; padding:9px 8px; font-size:12px; font-weight:600; cursor:pointer; transition:.12s; }
button:hover { border-color:var(--amber); }
button.active { background:#292012; border-color:var(--amber); color:var(--amber); }
button.rec-btn { background:#361316; border-color:var(--red); color:#ff8a84; font-size:13px; }
button.rec-btn.on { background:var(--red); color:#fff; }
.status { margin-top:10px; font-size:12px; color:var(--cyan); font-family:ui-monospace,monospace; }
input[type=file] { font-size:12px; color:var(--dim); width:100%; margin-top:4px; }
</style>
</head>
<body>
<header>
  <div class="brand"><span>YI PENG OS v4.1</span> · DIRECTOR WI-FI SCOPE</div>
  <div class="pills">
    <div id="p-conn" class="pill">LINK...</div>
    <div id="p-ire" class="pill">SPOT -- IRE</div>
    <div id="p-fps" class="pill">-- fps</div>
    <div id="p-batt" class="pill">BATT --</div>
  </div>
</header>
<div class="grid">
  <div class="panel">
    <div class="vf-wrap">
      <img id="vf" src="/stream.mjpg" crossorigin="anonymous" alt="GH5S LiveView">
      <div class="vf-hud">
        <span id="hud-left">DUAL NATIVE ISO 400 / 2500</span>
        <span id="hud-right">CLEAN GH5S LCD</span>
      </div>
    </div>
    <div class="scope-grid">
      <div class="scope-box">
        <div class="scope-hdr"><b>LUMA WAVEFORM (IRE)</b><span id="wf-clip">CLIP 92%</span></div>
        <canvas id="cv-wf" width="256" height="108"></canvas>
      </div>
      <div class="scope-box">
        <div class="scope-hdr"><b style="color:var(--rose)">32-BAND HISTOGRAM</b><span id="hi-mid">MID 45%</span></div>
        <canvas id="cv-hist" width="176" height="108"></canvas>
      </div>
    </div>
    <h3>Transport & Super-Resolution</h3>
    <div class="btns" style="margin-top:6px">
      <button id="btn-rec" class="rec-btn" onclick="cmd('toggle_rec','1')">● REC START / STOP</button>
      <button onclick="cmd('oneshot_af','1')">AF ONE-SHOT</button>
      <button onclick="cmd('capture','1')">STILL RAW</button>
      <button onclick="cmd('super_res_burst','4')">4x SUPER-RES</button>
      <button onclick="cmd('super_res_burst','8')">8x SUPER-RES</button>
      <button onclick="cmd('reconnect','1')">RE-LINK Wi-Fi</button>
    </div>
    <div class="status" id="msg">Ready.</div>
  </div>

  <div class="panel">
    <h3>Hardware 3D Film Simulations & Log</h3>
    <div class="btns">
      <button onclick="styleCmd('portra400',0)">Kodak Portra 400</button>
      <button onclick="styleCmd('classic_chrome',255)">Fuji Classic Chrome</button>
      <button onclick="styleCmd('portra400',4)">Fuji Eterna</button>
      <button onclick="styleCmd('portra400',5)">Fuji Classic Neg.</button>
      <button onclick="styleCmd('portra400',6)">Fuji Nostalgic Neg</button>
      <button onclick="styleCmd('kodachrome64',255)">Kodak Kodachrome 64</button>
      <button onclick="styleCmd('cinestill800t',255)">CineStill 800T</button>
      <button onclick="styleCmd('portra400',7)">Kodak 2383 Print</button>
      <button onclick="styleCmd('v_log_l',255)">V-Log L (77% Clip)</button>
      <button onclick="styleCmd('like709',255)">Like709</button>
      <button onclick="styleCmd('hlg',255)">HLG Rec.2020</button>
      <button onclick="styleCmd('l_monochrome_d',255)">L.Monochrome D</button>
    </div>

    <h3>Dual Native ISO</h3>
    <div class="btns">
      <button onclick="cmd('set_iso','160')">ISO 160</button>
      <button onclick="cmd('set_iso','400')">★ ISO 400 (Low)</button>
      <button onclick="cmd('set_iso','800')">ISO 800</button>
      <button onclick="cmd('set_iso','2500')">★ ISO 2500 (High)</button>
      <button onclick="cmd('set_iso','6400')">ISO 6400</button>
      <button onclick="cmd('set_iso','12800')">ISO 12800</button>
    </div>

    <h3>False Color & Cinema Guides (Phase-3 Native CGI)</h3>
    <div class="btns">
      <button onclick="cmd('set_fc','0')">FC OFF</button>
      <button onclick="cmd('set_fc','1')">FC Rec.709</button>
      <button onclick="cmd('set_fc','2')">FC V-Log L</button>
      <button onclick="cmd('set_mask','0')">Mask OFF</button>
      <button onclick="cmd('set_mask','2')">2.39:1 Scope</button>
      <button onclick="cmd('set_mask','1')">65:24 XPan</button>
      <button onclick="cmd('set_mask','10')">16:9</button>
      <button onclick="cmd('set_mask','6')">9:16 Vertical</button>
      <button onclick="cmd('set_mask','11')">4:5 Vertical</button>
      <button onclick="cmd('set_mask','7')">Phi 1.618</button>
    </div>

    <h3>Wireless .YP3 3D LUT Hot-Upload (2,304 B)</h3>
    <input type="file" accept=".yp3,.YP3" onchange="uploadLut(this)">
  </div>
</div>
<script>
let curVlog = false, curDemo = false, liveSpotIre = null;
const sampCv = document.createElement('canvas');
sampCv.width = 128; sampCv.height = 72;
const sampCtx = sampCv.getContext('2d', {willReadFrequently: true});

async function cmd(action, value, extra={}) {
  const r = await fetch('/api/cmd', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body:JSON.stringify(Object.assign({action, value}, extra))
  });
  const j = await r.json();
  renderState(j.state || {});
  if (!j.ok && j.error) document.getElementById('msg').textContent = j.error;
}
function styleCmd(style, bank) {
  const extra = (bank !== 255) ? {bank} : {};
  cmd('set_style', style, extra);
}
async function uploadLut(inp) {
  if (!inp.files.length) return;
  const buf = await inp.files[0].arrayBuffer();
  const r = await fetch('/api/upload_yp3', {method:'POST', body:buf});
  const j = await r.json();
  renderState(j.state || {});
  if (!j.ok && j.error) document.getElementById('msg').textContent = j.error;
}
function renderState(s) {
  if (!s) return;
  curDemo = !!s.demo;
  curVlog = (s.style === 'v_log_l') || (s.false_color === 2);
  const clipThr = curVlog ? 77 : 92;
  document.getElementById('wf-clip').textContent = curVlog ? 'V-LOG CLIP 77%' : 'CLIP 92%';
  document.getElementById('hi-mid').textContent = curVlog ? 'GRAY 42%' : 'GRAY 45%';
  const pc = document.getElementById('p-conn');
  pc.textContent = s.connected ? (s.native_cgi ? 'GH5S + /dev/mem' : 'GH5S LINKED') : 'OFFLINE';
  pc.className = 'pill' + (s.connected ? ' ok' : '');
  const ireVal = (s.native_cgi || s.demo) ? s.spot_ire : (liveSpotIre ?? s.spot_ire);
  const pire = document.getElementById('p-ire');
  pire.textContent = 'SPOT ' + (ireVal ?? '--') + '% IRE';
  pire.className = 'pill' + ((ireVal >= clipThr) ? ' clip' : '');
  document.getElementById('p-fps').textContent = (s.fps ?? 0) + ' fps';
  document.getElementById('p-batt').textContent = 'BATT ' + (s.batt ?? '--');
  const rb = document.getElementById('btn-rec');
  rb.className = 'rec-btn' + (s.rec ? ' on' : '');
  rb.textContent = s.rec ? '■ RECORDING (STOP)' : '● REC START / STOP';
  if (s.last_msg) document.getElementById('msg').textContent = s.last_msg;
  document.getElementById('hud-left').textContent = 'STYLE: ' + (s.style || '') + ' · ISO ' + (s.iso || '');
}

function renderScopes() {
  const vf = document.getElementById('vf');
  const wfCv = document.getElementById('cv-wf');
  const hiCv = document.getElementById('cv-hist');
  const wctx = wfCv.getContext('2d');
  const hctx = hiCv.getContext('2d');
  const W = 128, H = 72;
  let validFrame = false;
  if (vf && vf.complete && vf.naturalWidth > 8 && vf.naturalHeight > 8) {
    try {
      sampCtx.drawImage(vf, 0, 0, W, H);
      validFrame = true;
    } catch (e) {}
  }
  if (!validFrame && !curDemo) return;

  const hist = new Uint16Array(32);
  wctx.fillStyle = '#060606';
  wctx.fillRect(0, 0, wfCv.width, wfCv.height);
  const clipIre = curVlog ? 77 : 92;
  const midIre  = curVlog ? 42 : 45;

  if (validFrame) {
    const px = sampCtx.getImageData(0, 0, W, H).data;
    let cSum = 0, cCnt = 0;
    for (let cx = 0; cx < W; cx++) {
      const bins = new Uint8Array(64);
      for (let cy = 0; cy < H; cy++) {
        const idx = (cy * W + cx) << 2;
        const y = (77 * px[idx] + 150 * px[idx + 1] + 29 * px[idx + 2]) >> 8;
        bins[y >> 2]++;
        hist[y >> 3]++;
        if (cx >= 60 && cx < 68 && cy >= 32 && cy < 40) { cSum += y; cCnt++; }
      }
      const dx = cx << 1;
      for (let b = 0; b < 64; b++) {
        const c = bins[b];
        if (!c) continue;
        const ire = (b * 100) >> 6;
        const py = wfCv.height - 3 - Math.round((b / 63) * (wfCv.height - 6));
        wctx.fillStyle = (ire >= clipIre) ? '#ef4444' : (c >= 5 ? '#ffffff' : (c >= 2 ? '#38bdf8' : '#3a4a56'));
        wctx.fillRect(dx, py, 2, 2);
      }
    }
    if (cCnt > 0) liveSpotIre = Math.round(((cSum / cCnt) * 100) / 255);
  } else {
    const t = Date.now() * 0.0025;
    for (let cx = 0; cx < W; cx++) {
      const base = 0.42 + 0.22 * Math.sin(cx * 0.06 + t) + 0.08 * Math.cos(cx * 0.19 - t);
      for (let s = -2; s <= 2; s++) {
        const yn = Math.max(0.04, Math.min(0.95, base + s * 0.035));
        const b32 = Math.min(31, Math.floor(yn * 32));
        hist[b32] += 3;
        const py = wfCv.height - 3 - Math.round(yn * (wfCv.height - 6));
        wctx.fillStyle = (yn * 100 >= clipIre) ? '#ef4444' : (s === 0 ? '#ffffff' : '#38bdf8');
        wctx.fillRect(cx << 1, py, 2, 2);
      }
    }
  }

  /* Dashed V-Log 77% / Rec.709 92% clip & 18% middle gray guides */
  const yClip = wfCv.height - 3 - Math.round((clipIre / 100) * (wfCv.height - 6));
  const yMid  = wfCv.height - 3 - Math.round((midIre / 100) * (wfCv.height - 6));
  wctx.strokeStyle = '#ef4444'; wctx.setLineDash([4, 4]);
  wctx.beginPath(); wctx.moveTo(0, yClip); wctx.lineTo(wfCv.width, yClip); wctx.stroke();
  wctx.strokeStyle = '#38bdf888';
  wctx.beginPath(); wctx.moveTo(0, yMid); wctx.lineTo(wfCv.width, yMid); wctx.stroke();
  wctx.setLineDash([]);

  /* Render 32-band Luma Histogram */
  hctx.fillStyle = '#060606';
  hctx.fillRect(0, 0, hiCv.width, hiCv.height);
  let mx = 1;
  for (let i = 0; i < 32; i++) if (hist[i] > mx) mx = hist[i];
  const bw = Math.floor((hiCv.width - 8) / 32);
  const clipBin = Math.floor((clipIre * 32) / 100);
  for (let i = 0; i < 32; i++) {
    const bh = Math.round((hist[i] / mx) * (hiCv.height - 10));
    if (bh <= 0) continue;
    hctx.fillStyle = (i >= clipBin) ? '#ef4444' : ((i >= 11 && i <= 18) ? '#fb7185' : '#585858');
    hctx.fillRect(4 + i * bw, hiCv.height - 4 - bh, Math.max(2, bw - 1), bh);
  }
}

setInterval(renderScopes, 120);
setInterval(async () => {
  try {
    const r = await fetch('/api/state');
    renderState(await r.json());
  } catch (e) {}
}, 1500);
</script>
</body>
</html>
"""


def make_handler(bridge: GH5SWirelessBridge):
    class StudioHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            return

        def _send_json(self, code: int, obj: dict[str, object]) -> None:
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html"):
                raw = STUDIO_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if self.path.startswith("/api/state"):
                self._send_json(200, bridge.get_public_state())
                return

            if self.path.startswith("/stream.mjpg"):
                self.send_response(200)
                self.send_header("Cache-Control", "no-store, private")
                self.send_header("Pragma", "no-cache")
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=yipengframe")
                self.end_headers()
                seq = -1
                try:
                    while True:
                        seq, jpg = bridge.wait_next_jpeg(seq, timeout=1.0)
                        hdr = (
                            b"--yipengframe\r\n"
                            b"Content-Type: image/jpeg\r\n"
                            + f"Content-Length: {len(jpg)}\r\n\r\n".encode("ascii")
                        )
                        self.wfile.write(hdr)
                        self.wfile.write(jpg)
                        self.wfile.write(b"\r\n")
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    return

            self.send_error(404)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(min(length, 65536))
            if self.path == "/api/cmd":
                try:
                    payload = json.loads(body.decode("utf-8"))
                except ValueError:
                    self._send_json(400, {"ok": False, "error": "Invalid JSON"})
                    return
                res = bridge.execute_action(payload)
                self._send_json(200, res)
                return

            if self.path == "/api/upload_yp3":
                if len(body) != YP3_TOTAL_LEN:
                    self._send_json(400, {"ok": False, "error": f"Expected {YP3_TOTAL_LEN}-byte .YP3 file"})
                    return
                try:
                    res = bridge.upload_yp3_lut(body)
                    self._send_json(200, res)
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                return

            self.send_error(404)

    return StudioHandler


def run_self_test() -> int:
    """Offline unit self-test invoked by `tests/test_offline.py`."""
    from tools.cube_to_yp3 import build_yp3_bytes
    from patches.film_sim import film_fuji_eterna

    # 1. Verify UDP JPEG extractor with synthetic 148-byte Panasonic RTP header
    fake_pkt = b"\x00\x01" * 74 + PLACEHOLDER_JPEG + b"\x00\x00\x00\x00"
    extracted = extract_jpeg_from_packet(fake_pkt)
    assert extracted == PLACEHOLDER_JPEG, "UDP JPEG SOI..EOI extraction failed"

    # 2. Verify XML state parser
    st = parse_cam_xml_state(b"<camrply><result>ok</result><state><batt>3/3</batt><cammode>rec</cammode></state></camrply>")
    assert st.get("batt") == "3/3" and st.get("cammode") == "rec"

    # 3. Verify live HTTP Studio server + demo bridge + .YP3 upload roundtrip
    bridge = GH5SWirelessBridge(demo=True)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(bridge))
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2.0)
        conn.request("GET", "/api/state")
        s0 = json.loads(conn.getresponse().read().decode("utf-8"))
        assert s0["demo"] is True and s0["spot_ire"] == 42

        conn.request(
            "POST",
            "/api/cmd",
            body=json.dumps({"action": "set_style", "value": "portra400", "bank": 5}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        r1 = json.loads(conn.getresponse().read().decode("utf-8"))
        assert r1["ok"] is True and r1["state"]["film_bank"] == 5

        yp3 = build_yp3_bytes("EternaTest", film_fuji_eterna)
        conn.request("POST", "/api/upload_yp3", body=yp3)
        r2 = json.loads(conn.getresponse().read().decode("utf-8"))
        assert r2["ok"] is True and r2["label"] == "EternaTest" and r2["state"]["film_bank"] == 8
        conn.close()
    finally:
        srv.shutdown()
        srv.server_close()
        bridge.stop()

    print("[OK] yipeng_wifi_studio self-test passed (UDP JPEG, XML, HTTP API, .YP3 upload).")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Yi Peng Wireless Studio for Lumix DC-GH5S")
    ap.add_argument("--cam-ip", default=DEFAULT_CAM_IP, help="GH5S Wi-Fi IP (default: 192.168.54.1)")
    ap.add_argument("--udp-port", type=int, default=DEFAULT_UDP_PORT, help="Local UDP LiveView port (default: 49152)")
    ap.add_argument("--port", type=int, default=DEFAULT_HTTP_PORT, help="Local Web Studio port (default: 8085)")
    ap.add_argument("--bind", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    ap.add_argument("--demo", action="store_true", help="Run in offline Demo Studio mode without camera")
    ap.add_argument("--self-test", action="store_true", help="Run offline unit verification and exit")
    args = ap.parse_args(argv)

    if args.self_test:
        return run_self_test()

    bridge = GH5SWirelessBridge(cam_ip=args.cam_ip, udp_port=args.udp_port, demo=args.demo)
    bridge.start_background_workers()
    srv = ThreadingHTTPServer((args.bind, args.port), make_handler(bridge))
    print(f"[Yi Peng Wireless Studio] Serving at http://127.0.0.1:{args.port} (target GH5S: {args.cam_ip})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[Yi Peng Wireless Studio] Shutting down.")
    finally:
        srv.server_close()
        bridge.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
