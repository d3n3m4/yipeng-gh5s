#!/usr/bin/env python3
"""
Yi Peng Wireless Studio (`yipeng_wifi_studio.py`) — Always-On Wi-Fi Companion for Lumix DC-GH5S.

Connect your laptop, Raspberry Pi, or desktop to the GH5S Wi-Fi AP (192.168.54.1), run:
    python3 tools/yipeng_wifi_studio.py
and open http://127.0.0.1:8085 (or your host LAN IP from iPhone / iPad Safari).
On Linux with UFW enabled, allow inbound UDP 49152 from the camera AP subnet for 30 fps LiveView:
    sudo ufw allow from 192.168.54.0/24 to any port 49152 proto udp

Features:
  - Calm, rate-limited Panasonic `/cam.cgi` + SSDP/UPnP handshake (handles `ok_under_research`
    pairing wait loop and `/<MAC>/Server0/ddd` SSDP discovery cleanly).
  - Live UDP 49152 MJPEG viewfinder relay (`/stream.mjpg`) with automatic SOI..EOI extraction.
  - Automatic Always-On RTOS Tunnel detection (zero `rootfs1` flash required — runs inside
    `postboot4` via `/cam.cgi` `YP_...` + `getinfo&type=lens`): live control of all 9 LUT banks
    (`Portra 400`, `Fuji Classic Chrome / Eterna / Classic Neg / Nostalgic Neg`, `Kodachrome 64`,
    `CineStill 800T`, `Kodak 2383`, wireless `.YP3` 3D LUT upload), False Color (`Rec.709` /
    `V-Log L`), Luma Waveform 60 fps, all 19 Cinema/Anamorphic Guides, Venus Organic/Pure ISP,
    High-Res RAW Burst mode, and real-time Spot IRE % telemetry!
  - Optional fallback to legacy `wifi_web/yipeng.cgi` if installed on `rootfs1`.
  - `--demo` mode for offline UI preview and `--self-test` for automated CI verification.
"""
from __future__ import annotations

import argparse
import base64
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


def parse_rtos_telemetry(raw_bytes: bytes) -> dict[str, object] | None:
    """
    Parse Always-On RTOS Wi-Fi bridge reply from `/cam.cgi?mode=getinfo&type=lens`:
      `ok,YP,<magic>,<spot_ire>,<fc>,<wf>,<mask>,<bank>,<isp>,<hires>,<ar>,<lut_rc>,<sd_lut_name>`
    """
    txt = raw_bytes.decode("utf-8", errors="replace").strip()
    if not txt.startswith("ok,YP,"):
        return None
    parts = txt.split(",", 12)
    if len(parts) < 12:
        return None
    try:
        magic = int(parts[2])
        if (magic >> 16) != 0x5950:
            return None
        return {
            "magic": magic,
            "spot_ire": int(parts[3]),
            "false_color": int(parts[4]),
            "waveform": int(parts[5]),
            "cropmask": int(parts[6]),
            "film_bank": int(parts[7]),
            "isp_organic": int(parts[8]),
            "hires_mode": int(parts[9]),
            "aspect_ratio": int(parts[10]),
            "lut_rc": int(parts[11]),
            "sd_lut_name": parts[12] if len(parts) > 12 else "",
        }
    except ValueError:
        return None


def encode_yp3_rtos_chunks(yp3_bytes: bytes, chunk_raw: int = 18) -> list[str]:
    """
    Encode 2,304-byte `.YP3` container into pure [A-Za-z0-9_-] <=31-byte RTOS tunnel commands:
      `YP_D<3hex_off><base64url>` (18 raw bytes -> 24 base64url chars -> 31 chars total, 128 chunks).
    """
    assert len(yp3_bytes) == YP3_TOTAL_LEN
    cmds: list[str] = []
    for off in range(0, len(yp3_bytes), chunk_raw):
        piece = yp3_bytes[off : off + chunk_raw]
        b64 = base64.urlsafe_b64encode(piece).decode("ascii").rstrip("=")
        cmds.append(f"YP_D{off:03X}{b64}")
    return cmds


class GH5SWirelessBridge:
    """Rate-limited, thread-safe controller for Lumix DC-GH5S Wi-Fi (`/cam.cgi` + Always-On RTOS tunnel + UDP 49152)."""

    def __init__(
        self,
        cam_ip: str = DEFAULT_CAM_IP,
        cam_port: int = 80,
        udp_port: int = DEFAULT_UDP_PORT,
        demo: bool = False,
        min_gap_sec: float = 0.14,
    ) -> None:
        self.cam_ip = cam_ip
        self.cam_port = cam_port
        self.udp_port = udp_port
        self.demo = demo

        self._http_lock = threading.Lock()
        self._connect_lock = threading.Lock()
        self._last_req_ts = 0.0
        self._min_gap_sec = min_gap_sec  # Calm >=140 ms spacing prevents GH5S HTTP server congestion

        self._frame_lock = threading.Condition()
        self._latest_jpeg: bytes = PLACEHOLDER_JPEG
        self._frame_seq: int = 0
        self._fps: float = 0.0

        self.connected: bool = demo
        self.has_rtos_tunnel: bool = demo
        self.has_native_cgi: bool = demo
        self.udn: str = FALLBACK_LUMIX_UDN
        self.state: dict[str, object] = {
            "connected": demo,
            "demo": demo,
            "native_cgi": demo,
            "rtos_tunnel": demo,
            "cam_ip": cam_ip,
            "style": "portra400",
            "film_bank": 0,
            "iso": "400",
            "wb": "daylight",
            "rec": False,
            "false_color": 0,
            "waveform": 0,
            "cropmask": 0,
            "isp_organic": 1 if demo else 0,
            "hires_mode": 0,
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
    def _cam_http(
        self,
        path: str,
        method: str = "GET",
        body: bytes | None = None,
        timeout: float = 2.5,
        gap_sec: float | None = None,
    ) -> tuple[int, bytes]:
        min_gap = self._min_gap_sec if gap_sec is None else gap_sec
        with self._http_lock:
            elapsed = time.monotonic() - self._last_req_ts
            if elapsed < min_gap:
                time.sleep(min_gap - elapsed)
            conn = http.client.HTTPConnection(self.cam_ip, self.cam_port, timeout=timeout)
            try:
                headers = {"User-Agent": "Panasonic Image App / YiPengStudio 6.2"}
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

    def _ssdp_discover_ddd_url(self) -> str | None:
        """Query GH5S SSDP (UDP 1900) to get exact `/<MAC>/Server0/ddd` location."""
        msearch = (
            "M-SEARCH * HTTP/1.1\r\n"
            f"HOST: {self.cam_ip}:1900\r\n"
            'MAN: "ssdp:discover"\r\n'
            "MX: 1\r\n"
            "ST: urn:schemas-upnp-org:device:MediaServer:1\r\n\r\n"
        ).encode("ascii")
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.settimeout(0.8)
            sock.sendto(msearch, (self.cam_ip, 1900))
            for _ in range(4):
                pkt, _ = sock.recvfrom(4096)
                m = re.search(rb"(?i)LOCATION:\s*(http://[^\r\n]+)", pkt)
                if m:
                    return m.group(1).decode("ascii", errors="replace").strip()
        except OSError:
            return None
        finally:
            sock.close()
        return None

    def _discover_udn(self) -> str:
        candidates: list[tuple[str, int, str]] = []
        loc = self._ssdp_discover_ddd_url()
        if loc:
            u = urllib.parse.urlparse(loc)
            if u.hostname:
                candidates.append((u.hostname, u.port or 60606, u.path or "/Server0/ddd"))
        candidates.append((self.cam_ip, 60606, "/Server0/ddd"))
        for host, port, path in candidates:
            try:
                conn = http.client.HTTPConnection(host, port, timeout=1.5)
                conn.request("GET", path)
                xml_txt = conn.getresponse().read().decode("utf-8", errors="replace")
                conn.close()
                m = re.search(r"uuid:([0-9A-Fa-f-]+)", xml_txt)
                if m:
                    return m.group(1)
            except OSError:
                continue
        return FALLBACK_LUMIX_UDN

    def _rtos_cmd(self, yp_cmd: str, timeout: float = 2.0, gap_sec: float | None = None) -> bytes:
        return self._cam_req_ok(
            f"/cam.cgi?mode=setsetting&type=device_name&value={yp_cmd}",
            timeout=timeout,
            gap_sec=gap_sec,
        )

    def _poll_rtos_telemetry(self) -> dict[str, object] | None:
        code1, _ = self._cam_http("/cam.cgi?mode=setsetting&type=device_name&value=YP_Q", timeout=1.5)
        if code1 != 200:
            return None
        code2, raw = self._cam_http("/cam.cgi?mode=getinfo&type=lens", timeout=1.5)
        if code2 != 200:
            return None
        d = parse_rtos_telemetry(raw)
        if d is not None:
            self._merge_native_dict(d)
        return d

    def connect_camera(self, max_pair_attempts: int = 20, pair_wait_sec: float = 1.0, force: bool = False) -> bool:
        if self.demo:
            return True
        with self._connect_lock:
            if self.connected and not force:
                return True
            try:
                self.udn = self._discover_udn()
                paired = False
                last_txt = ""
                for _ in range(max_pair_attempts):
                    code, raw = self._cam_http(
                        f"/cam.cgi?mode=accctrl&type=req_acc&value={self.udn}&value2=YiPengStudio"
                    )
                    txt = raw.decode("utf-8", errors="replace").strip()
                    last_txt = txt
                    low = txt.lower()
                    if code == 200 and (low == "ok" or low.startswith("ok,")):
                        paired = True
                        break
                    if "err_user_refused" in low:
                        self.connected = False
                        self._fps = 0.0
                        self.state["connected"] = False
                        self.state["last_msg"] = "Pairing refused on GH5S LCD — tap 'Yes' to allow remote control"
                        return False
                    self.state["last_msg"] = f"Tap 'Yes' on GH5S LCD to pair ({txt[:40]})"
                    time.sleep(pair_wait_sec)

                if not paired:
                    self.connected = False
                    self._fps = 0.0
                    self.state["connected"] = False
                    self.state["last_msg"] = f"Pairing timed out waiting for GH5S approval ({last_txt[:40]})"
                    return False

                self._cam_http("/cam.cgi?mode=setsetting&type=device_name&value=YiPengStudio")
                self._cam_http("/cam.cgi?mode=camcmd&value=recmode")
                self._cam_http(f"/cam.cgi?mode=startstream&value={self.udp_port}")

                # 1. Probe Always-On RTOS Wi-Fi tunnel (`postboot4` + `postboot5`, zero rootfs1 flash!)
                self.has_rtos_tunnel = False
                self.has_native_cgi = False
                try:
                    if self._poll_rtos_telemetry() is not None:
                        self.has_rtos_tunnel = True
                        self.has_native_cgi = True
                except OSError:
                    self.has_rtos_tunnel = False

                # 2. Optional fallback to legacy Phase-3 `/yipeng.cgi` on rootfs1
                if not self.has_rtos_tunnel:
                    try:
                        c2, r2 = self._cam_http("/yipeng.cgi?op=status", timeout=1.0)
                        if c2 == 200 and b'"magic"' in r2:
                            self.has_native_cgi = True
                            self._merge_native_status(r2)
                    except OSError:
                        self.has_native_cgi = False

                self.state["rtos_tunnel"] = self.has_rtos_tunnel
                self.state["native_cgi"] = self.has_native_cgi
                self.connected = True
                self.state["connected"] = True
                if self.has_rtos_tunnel:
                    self.state["last_msg"] = "Connected to GH5S (Always-On RTOS Tunnel + LiveView)"
                elif self.has_native_cgi:
                    self.state["last_msg"] = "Connected to GH5S (Native /dev/mem CGI + LiveView)"
                else:
                    self.state["last_msg"] = f"Connected to GH5S ({self.cam_ip} UDP:{self.udp_port})"
                return True
            except OSError as exc:
                self.connected = False
                self._fps = 0.0
                self.state["connected"] = False
                self.state["last_msg"] = f"Offline ({exc.__class__.__name__}) — join GH5S Wi-Fi AP ({self.cam_ip})"
                return False

    def _merge_native_dict(self, d: dict[str, object]) -> None:
        for k in (
            "spot_ire", "false_color", "waveform", "cropmask",
            "film_bank", "isp_organic", "hires_mode", "sd_lut_name",
        ):
            if k in d:
                self.state[k] = d[k]

    def _merge_native_status(self, raw_json: bytes) -> None:
        try:
            d = json.loads(raw_json.decode("utf-8", errors="replace"))
            self._merge_native_dict(d)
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
                self._fps = 0.0
                frames_in_window = 0
                t_window = time.monotonic()
                continue
            except OSError:
                self._fps = 0.0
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
                if self.has_rtos_tunnel:
                    self._poll_rtos_telemetry()
                elif self.has_native_cgi:
                    c2, r2 = self._cam_http("/yipeng.cgi?op=status", timeout=1.0)
                    if c2 == 200:
                        self._merge_native_status(r2)
                if self._fps == 0.0:
                    self._cam_http(f"/cam.cgi?mode=startstream&value={self.udp_port}")
            except OSError:
                self.connected = False
                self._fps = 0.0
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
    def _cam_req_ok(self, path: str, timeout: float = 2.5, gap_sec: float | None = None) -> bytes:
        code, body = self._cam_http(path, timeout=timeout, gap_sec=gap_sec)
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

        if act == "reconnect":
            if not self.connect_camera(force=True):
                return {"ok": False, "error": str(self.state["last_msg"]), "state": self.get_public_state()}
            return {"ok": True, "state": self.get_public_state()}

        if not self.connected and not self.connect_camera():
            return {"ok": False, "error": str(self.state["last_msg"]), "state": self.get_public_state()}

        try:
            if act == "set_style":
                cam_style = PHOTO_STYLE_MAP.get(val, "portrait")
                self._cam_req_ok(f"/cam.cgi?mode=setsetting&type=colormode&value={cam_style}")
                if "bank" in payload and self.has_native_cgi:
                    b_id = int(payload["bank"])
                    if self.has_rtos_tunnel:
                        self._rtos_cmd(f"YP_BK{b_id}")
                    else:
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
                count = max(2, min(12, int(val or "6")))
                for _i in range(count):
                    self._cam_req_ok("/cam.cgi?mode=camcmd&value=capture")
                    time.sleep(0.32)
                self.state["last_msg"] = f"Captured {count}x Handheld Super-Res RAW stack!"

            elif act in ("set_fc", "set_wf", "set_mask", "set_bank", "set_isp", "set_hires") and self.has_native_cgi:
                iv = int(val)
                if self.has_rtos_tunnel:
                    pfx = {
                        "set_fc": "YP_FC",
                        "set_wf": "YP_WF",
                        "set_mask": "YP_MK",
                        "set_bank": "YP_BK",
                        "set_isp": "YP_ISP",
                        "set_hires": "YP_HR",
                    }[act]
                    self._rtos_cmd(f"{pfx}{iv}")
                else:
                    self._cam_req_ok(f"/yipeng.cgi?op={act}&val={iv}")
                key = {
                    "set_fc": "false_color",
                    "set_wf": "waveform",
                    "set_mask": "cropmask",
                    "set_bank": "film_bank",
                    "set_isp": "isp_organic",
                    "set_hires": "hires_mode",
                }[act]
                self.state[key] = iv
                self.state["last_msg"] = f"Yi Peng {key} -> {iv}"

            else:
                return {"ok": False, "error": f"Unsupported action or Yi Peng Always-On OS not active: {act}", "state": self.get_public_state()}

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
        elif act == "set_wf":
            self.state["waveform"] = int(val)
        elif act == "set_mask":
            self.state["cropmask"] = int(val)
        elif act == "set_bank":
            self.state["film_bank"] = int(val)
        elif act == "set_isp":
            self.state["isp_organic"] = int(val)
        elif act == "set_hires":
            self.state["hires_mode"] = int(val)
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
                "error": f"Verified '{label}' (CRC 0x{crc:08x}). Copy as LUT1.YP3 to SD card (or enable Yi Peng Always-On OS for wireless RAM push).",
                "state": self.get_public_state(),
            }
        if self.has_rtos_tunnel:
            chunk_gap = min(self._min_gap_sec, 0.035)
            self._rtos_cmd("YP_L0", gap_sec=chunk_gap)
            for cmd_str in encode_yp3_rtos_chunks(yp3_bytes):
                self._rtos_cmd(cmd_str, gap_sec=chunk_gap)
            self._rtos_cmd("YP_LC", gap_sec=chunk_gap)
            telem = self._poll_rtos_telemetry()
            if telem is not None and int(telem.get("lut_rc", 0)) != 0:
                rc = int(telem["lut_rc"])
                return {"ok": False, "error": f"GH5S RTOS rejected .YP3 upload (rc={rc})", "state": self.get_public_state()}
            self._cam_http("/cam.cgi?mode=setsetting&type=colormode&value=portrait")
            self.state["sd_lut_name"] = label
            self.state["film_bank"] = 8
            self.state["style"] = "portra400"
            self.state["last_msg"] = f"Hot-loaded wireless .YP3 LUT '{label}' via Always-On RTOS!"
            return {"ok": True, "label": label, "state": self.get_public_state()}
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
<title>Yi Peng OS v6.2 — Wireless Director Studio</title>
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
.vf-wrap img, .vf-wrap canvas { width:100%; height:100%; object-fit:contain; display:block; }
.vf-offline { position:absolute; inset:0; background:rgba(0,0,0,.62); display:flex; align-items:center; justify-content:center; text-align:center; padding:16px; font-size:14px; font-weight:700; color:var(--amber); letter-spacing:.03em; pointer-events:none; }
.vf-offline.hidden { display:none; }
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
  <div class="brand"><span>YI PENG OS v6.2</span> · ALWAYS-ON WI-FI STUDIO</div>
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
      <canvas id="vf" width="640" height="432"></canvas>
      <div id="vf-offline" class="vf-offline">OFFLINE — Connect PC Wi-Fi to GH5S AP (192.168.54.1)</div>
      <div class="vf-hud">
        <span id="hud-left">DUAL NATIVE ISO 400 / 2500</span>
        <span id="hud-right">CLEAN GH5S LCD</span>
      </div>
    </div>
    <div class="scope-grid">
      <div class="scope-box">
        <div class="scope-hdr"><b>LUMA WAVEFORM (IRE)</b><span id="wf-clip">CLIP 92%</span></div>
        <canvas id="cv-wf" width="512" height="216"></canvas>
      </div>
      <div class="scope-box">
        <div class="scope-hdr"><b style="color:var(--rose)">64-BAND HISTOGRAM</b><span id="hi-mid">MID 45%</span></div>
        <canvas id="cv-hist" width="352" height="216"></canvas>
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

    <h3>Scopes, Organic ISP &amp; 19 Cinema Guides (Always-On RTOS)</h3>
    <div class="btns">
      <button onclick="cmd('set_fc','0')">FC OFF</button>
      <button onclick="cmd('set_fc','1')">FC Rec.709</button>
      <button onclick="cmd('set_fc','2')">FC V-Log L</button>
      <button onclick="cmd('set_wf','0')">WF OFF</button>
      <button onclick="cmd('set_wf','1')">WF Bottom-R</button>
      <button onclick="cmd('set_wf','3')">WF Spot</button>
      <button onclick="cmd('set_isp','0')">ISP Stock</button>
      <button onclick="cmd('set_isp','1')">ISP Organic</button>
      <button onclick="cmd('set_isp','2')">ISP Pure</button>
      <button onclick="cmd('set_hires','0')">Hi-Res OFF</button>
      <button onclick="cmd('set_hires','1')">Hi-Res 6 RAW</button>
      <button onclick="cmd('set_hires','2')">Hi-Res 8 RAW</button>
      <button onclick="cmd('set_mask','0')">Mask OFF</button>
      <button onclick="cmd('set_mask','2')">2.39:1 Scope</button>
      <button onclick="cmd('set_mask','1')">65:24 XPan</button>
      <button onclick="cmd('set_mask','12')">2.0x Ana</button>
      <button onclick="cmd('set_mask','13')">1.5x Ana</button>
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
let curVlog = false, curDemo = false, liveSpotIre = null, hasValidFrame = false, frameSeq = -1;
const SAMP_W = 512, SAMP_H = 180;
const sampCv = document.createElement('canvas');
sampCv.width = SAMP_W; sampCv.height = SAMP_H;
const sampCtx = sampCv.getContext('2d', {willReadFrequently: true});
let wfImgBuf = null;

async function pumpFrames() {
  const vf = document.getElementById('vf');
  const vctx = vf.getContext('2d');
  while (true) {
    try {
      const r = await fetch('/frame.jpg?after=' + frameSeq, {cache:'no-store'});
      if (r.ok) {
        const ns = parseInt(r.headers.get('X-Frame-Seq') || '-1', 10);
        const blob = await r.blob();
        if (ns !== frameSeq || frameSeq < 0) {
          const bmp = await createImageBitmap(blob);
          if (bmp.width > 8 && bmp.height > 8) {
            if (vf.width !== bmp.width || vf.height !== bmp.height) {
              vf.width = bmp.width; vf.height = bmp.height;
            }
            vctx.drawImage(bmp, 0, 0);
            sampCtx.drawImage(bmp, 0, 0, SAMP_W, SAMP_H);
            hasValidFrame = true;
          }
          bmp.close();
          frameSeq = ns;
        }
      } else {
        await new Promise(ok => setTimeout(ok, 400));
      }
    } catch (e) {
      await new Promise(ok => setTimeout(ok, 500));
    }
  }
}
pumpFrames();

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
  pc.textContent = s.connected ? (s.rtos_tunnel ? 'GH5S ALWAYS-ON' : (s.native_cgi ? 'GH5S + CGI' : 'GH5S LINKED')) : 'OFFLINE';
  pc.className = 'pill' + (s.connected ? ' ok' : '');
  const ov = document.getElementById('vf-offline');
  if (ov) ov.className = 'vf-offline' + ((s.connected || s.demo) ? ' hidden' : '');
  document.getElementById('hud-right').textContent = (s.connected || s.demo) ? ('● LIVE #' + Math.max(0, frameSeq)) : 'OFFLINE';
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
  const wfCv = document.getElementById('cv-wf');
  const hiCv = document.getElementById('cv-hist');
  const wctx = wfCv.getContext('2d');
  const hctx = hiCv.getContext('2d');
  const validFrame = hasValidFrame;
  if (!validFrame && !curDemo) return;

  const wfW = wfCv.width, wfH = wfCv.height;
  if (!wfImgBuf || wfImgBuf.width !== wfW || wfImgBuf.height !== wfH) {
    wfImgBuf = wctx.createImageData(wfW, wfH);
  }
  const out = wfImgBuf.data;
  for (let i = 0; i < out.length; i += 4) {
    out[i] = 6; out[i + 1] = 6; out[i + 2] = 6; out[i + 3] = 255;
  }

  const hist = new Uint32Array(64);
  const clipIre = curVlog ? 77 : 92;
  const midIre  = curVlog ? 42 : 45;
  const clipY   = Math.round((clipIre * 255) / 100);
  const yScale  = (wfH - 12) / 255;

  if (validFrame) {
    const px = sampCtx.getImageData(0, 0, SAMP_W, SAMP_H).data;
    let cSum = 0, cCnt = 0;
    const cx0 = (SAMP_W >> 1) - 16, cx1 = (SAMP_W >> 1) + 16;
    const cy0 = (SAMP_H >> 1) - 10, cy1 = (SAMP_H >> 1) + 10;
    for (let cy = 0; cy < SAMP_H; cy++) {
      const rowOff = cy * SAMP_W;
      const inCy = (cy >= cy0 && cy < cy1);
      for (let cx = 0; cx < SAMP_W; cx++) {
        const idx = (rowOff + cx) << 2;
        const y = (77 * px[idx] + 150 * px[idx + 1] + 29 * px[idx + 2]) >> 8;
        hist[y >> 2]++;
        if (inCy && cx >= cx0 && cx < cx1) { cSum += y; cCnt++; }
        const py = (wfH - 6) - Math.round(y * yScale);
        const o = (py * wfW + cx) << 2;
        if (y >= clipY) {
          out[o]     = Math.min(255, out[o] + 72);
          out[o + 1] = Math.min(255, out[o + 1] + 18);
          out[o + 2] = Math.min(255, out[o + 2] + 18);
        } else {
          out[o]     = Math.min(255, out[o] + 16);
          out[o + 1] = Math.min(255, out[o + 1] + 46);
          out[o + 2] = Math.min(255, out[o + 2] + 64);
        }
      }
    }
    if (cCnt > 0) liveSpotIre = Math.round(((cSum / cCnt) * 100) / 255);
  } else {
    const t = Date.now() * 0.0025;
    for (let cx = 0; cx < wfW; cx++) {
      const base = 0.42 + 0.22 * Math.sin(cx * 0.015 + t) + 0.08 * Math.cos(cx * 0.048 - t);
      for (let s = -4; s <= 4; s++) {
        const yn = Math.max(0.03, Math.min(0.96, base + s * 0.018));
        const y = Math.round(yn * 255);
        hist[y >> 2] += 4;
        const py = (wfH - 6) - Math.round(y * yScale);
        const o = (py * wfW + cx) << 2;
        const w = (s === 0) ? 3 : 1;
        if (y >= clipY) {
          out[o] = Math.min(255, out[o] + 75 * w); out[o + 1] = Math.min(255, out[o + 1] + 20 * w); out[o + 2] = Math.min(255, out[o + 2] + 20 * w);
        } else {
          out[o] = Math.min(255, out[o] + 28 * w); out[o + 1] = Math.min(255, out[o + 1] + 65 * w); out[o + 2] = Math.min(255, out[o + 2] + 85 * w);
        }
      }
    }
  }
  wctx.putImageData(wfImgBuf, 0, 0);

  /* Subtle 25/50/75 IRE graticule + dashed V-Log 77% / Rec.709 92% clip & middle gray guides */
  wctx.lineWidth = 1;
  wctx.strokeStyle = 'rgba(255,255,255,0.09)';
  for (const g of [25, 50, 75]) {
    const yg = (wfH - 6) - Math.round((g / 100) * (wfH - 12)) + 0.5;
    wctx.beginPath(); wctx.moveTo(0, yg); wctx.lineTo(wfW, yg); wctx.stroke();
  }
  const yClip = (wfH - 6) - Math.round((clipIre / 100) * (wfH - 12)) + 0.5;
  const yMid  = (wfH - 6) - Math.round((midIre / 100) * (wfH - 12)) + 0.5;
  wctx.strokeStyle = '#ef4444cc'; wctx.setLineDash([6, 6]);
  wctx.beginPath(); wctx.moveTo(0, yClip); wctx.lineTo(wfW, yClip); wctx.stroke();
  wctx.strokeStyle = '#38bdf888';
  wctx.beginPath(); wctx.moveTo(0, yMid); wctx.lineTo(wfW, yMid); wctx.stroke();
  wctx.setLineDash([]);

  /* Render crisp 64-band Luma Histogram */
  hctx.fillStyle = '#060606';
  hctx.fillRect(0, 0, hiCv.width, hiCv.height);
  let mx = 1;
  for (let i = 0; i < 64; i++) if (hist[i] > mx) mx = hist[i];
  const bw = (hiCv.width - 12) / 64;
  const clipBin = Math.floor((clipIre * 64) / 100);
  for (let i = 0; i < 64; i++) {
    const bh = Math.round((hist[i] / mx) * (hiCv.height - 16));
    if (bh <= 0) continue;
    hctx.fillStyle = (i >= clipBin) ? '#ef4444' : ((i >= 22 && i <= 36) ? '#fb7185' : '#646464');
    hctx.fillRect(6 + Math.round(i * bw), hiCv.height - 6 - bh, Math.max(2, Math.floor(bw) - 1), bh);
  }
}

setInterval(renderScopes, 66);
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

            if self.path.startswith("/frame.jpg"):
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                try:
                    after = int(qs.get("after", ["-1"])[0])
                except ValueError:
                    after = -1
                seq, jpg = bridge.wait_next_jpeg(after, timeout=1.0)
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(jpg)))
                self.send_header("Cache-Control", "no-store, private")
                self.send_header("X-Frame-Seq", str(seq))
                self.end_headers()
                try:
                    self.wfile.write(jpg)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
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

    # 4. Verify live Always-On RTOS Wi-Fi tunnel + ok_under_research pairing + 128-chunk .YP3 upload
    mock_state = {
        "pair_calls": 0, "armed": False, "fc": 0, "wf": 0, "mk": 0,
        "bk": 0, "isp": 0, "hr": 0, "lut_rc": 255, "buf": bytearray(YP3_TOTAL_LEN),
    }

    class MockGH5SHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            return

        def do_GET(self) -> None:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            mode = q.get("mode", [""])[0]
            body = b"<camrply><result>ok</result></camrply>"
            if mode == "accctrl":
                mock_state["pair_calls"] += 1
                if mock_state["pair_calls"] < 3:
                    body = b"ok_under_research,GH5S-TEST,remote,open"
                else:
                    body = b"ok,GH5S-TEST,remote,open"
            elif mode == "setsetting" and q.get("type", [""])[0] == "device_name":
                v = q.get("value", [""])[0]
                assert len(v) <= 31 and re.fullmatch(r"[A-Za-z0-9_-]+", v), f"Invalid RTOS tunnel cmd: {v!r}"
                if v == "YP_Q":
                    mock_state["armed"] = True
                elif v.startswith("YP_FC"):
                    mock_state["fc"] = int(v[5:])
                elif v.startswith("YP_WF"):
                    mock_state["wf"] = int(v[5:])
                elif v.startswith("YP_MK"):
                    mock_state["mk"] = int(v[5:])
                elif v.startswith("YP_BK"):
                    mock_state["bk"] = int(v[5:])
                elif v.startswith("YP_ISP"):
                    mock_state["isp"] = int(v[6:])
                elif v.startswith("YP_HR"):
                    mock_state["hr"] = int(v[5:])
                elif v == "YP_L0":
                    mock_state["buf"] = bytearray(YP3_TOTAL_LEN)
                    mock_state["lut_rc"] = 255
                elif v.startswith("YP_D"):
                    off = int(v[4:7], 16)
                    b64 = v[7:]
                    pad = "=" * ((-len(b64)) % 4)
                    raw = base64.urlsafe_b64decode(b64 + pad)
                    mock_state["buf"][off : off + len(raw)] = raw
                elif v == "YP_LC":
                    verify_yp3_bytes(bytes(mock_state["buf"]))
                    mock_state["lut_rc"] = 0
                    mock_state["bk"] = 8
            elif mode == "getinfo" and q.get("type", [""])[0] == "lens":
                if mock_state["armed"]:
                    mock_state["armed"] = False
                    body = (
                        f"ok,YP,{0x59503530},51,{mock_state['fc']},{mock_state['wf']},"
                        f"{mock_state['mk']},{mock_state['bk']},{mock_state['isp']},"
                        f"{mock_state['hr']},{0x0300},{mock_state['lut_rc']},EternaTest"
                    ).encode("ascii")
                else:
                    body = b"ok,2304/256,768/256,mft,LUMIX"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    mock_srv = ThreadingHTTPServer(("127.0.0.1", 0), MockGH5SHandler)
    mock_port = mock_srv.server_address[1]
    threading.Thread(target=mock_srv.serve_forever, daemon=True).start()
    try:
        b2 = GH5SWirelessBridge(cam_ip="127.0.0.1", cam_port=mock_port, demo=False, min_gap_sec=0.0)
        b2._discover_udn = lambda: FALLBACK_LUMIX_UDN  # skip network SSDP in unit test
        assert b2.connect_camera(max_pair_attempts=5, pair_wait_sec=0.01) is True
        assert mock_state["pair_calls"] == 3, "Must wait past ok_under_research until ok,"
        assert b2.has_rtos_tunnel is True and b2.state["spot_ire"] == 51
        assert b2.execute_action({"action": "set_mask", "value": "14"})["ok"] is True
        assert b2.execute_action({"action": "set_wf", "value": "2"})["ok"] is True
        assert b2.execute_action({"action": "set_isp", "value": "2"})["ok"] is True
        assert b2.execute_action({"action": "set_hires", "value": "2"})["ok"] is True
        assert (mock_state["mk"], mock_state["wf"], mock_state["isp"], mock_state["hr"]) == (14, 2, 2, 2)
        yp3_2 = build_yp3_bytes("EternaTest", film_fuji_eterna)
        up = b2.upload_yp3_lut(yp3_2)
        assert up["ok"] is True and bytes(mock_state["buf"]) == yp3_2
    finally:
        mock_srv.shutdown()
        mock_srv.server_close()

    print("[OK] yipeng_wifi_studio self-test passed (UDP JPEG, XML, pairing, Always-On RTOS tunnel, .YP3 upload).")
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
