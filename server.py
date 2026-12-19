import struct
import threading
import time
import webbrowser
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import christmas_tree as ct

ROOT = Path(__file__).resolve().parent
MUSIC_FILE = ROOT / "Jingle Bells - Instrumental Christmas Music  Orchestra.mp3"
HOST, PORT = "127.0.0.1", 8765


def to_png(img):
    h, w, _ = img.shape
    raw = np.hstack([np.zeros((h, 1), np.uint8), img.reshape(h, w * 3)]).tobytes()

    def chunk(tag, data):
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 1))
        + chunk(b"IEND", b"")
    )


class ShowEngine:
    def __init__(self):
        self.sky = ct.SkyAct()
        self.room = ct.RoomScene()
        self.t = 0.0
        self.running = False
        self.paused = False
        self.seq = 0
        self.png = b""
        self.cond = threading.Condition()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _render_frame(self, dt):
        if not self.paused:
            self.t += dt
        t = self.t
        fade_start = ct.ACT2_END - 1.1
        room_t = t - fade_start

        if t <= ct.ACT2_END:
            if not self.paused:
                self.sky.step(dt, t)
            lit_sky, gid_sky = self.sky.render(t)

        if t >= fade_start:
            if not self.paused:
                self.room.step(dt, t, room_t)
            lit_room, gid_room, _ = self.room.render(t, room_t)

        if t < fade_start:
            lit, gid = lit_sky, gid_sky
        elif t <= ct.ACT2_END:
            a = (t - fade_start) / (ct.ACT2_END - fade_start)
            a = a * a * (3.0 - 2.0 * a)
            lit = lit_sky * (1.0 - a) + lit_room * a
            gid = gid_room if a > 0.5 else gid_sky
        else:
            lit, gid = lit_room, gid_room

        if t < 0.5:
            lit = lit * (t / 0.5)

        return to_png(ct.to_pixels(lit, gid))

    def _loop(self):
        last = time.time()
        while True:
            with self.cond:
                while not self.running:
                    self.cond.wait(timeout=0.2)
                    last = time.time()
            now = time.time()
            dt = min(0.08, max(0.001, now - last))
            last = now
            png = self._render_frame(dt)
            with self.cond:
                self.png = png
                self.seq += 1
                self.cond.notify_all()
            elapsed = time.time() - now
            sleep_s = max(0.002, (1.0 / 26.0) - elapsed)
            time.sleep(sleep_s)

    def start(self, reset=True):
        with self.cond:
            if reset:
                self.t = 0.0
                self.sky.reset()
                self.room.reset_gifts()
                self.paused = False
            self.running = True
            self.cond.notify_all()

    def stop(self):
        with self.cond:
            self.running = False
            self.cond.notify_all()

    def toggle_pause(self):
        with self.cond:
            self.paused = not self.paused
            return self.paused

    def get_frame(self, after_seq):
        with self.cond:
            if self.seq <= after_seq or not self.png:
                self.cond.wait(timeout=0.12)
            return self.seq, self.png


ENGINE = ShowEngine()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, ctype, body):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_music(self, send_body=True):
        if not MUSIC_FILE.is_file():
            self.send_error(404)
            return
        size = MUSIC_FILE.stat().st_size
        start, end = 0, size - 1
        status = 200
        range_hdr = self.headers.get("Range")
        if range_hdr and range_hdr.startswith("bytes="):
            spec = range_hdr[6:].split(",", 1)[0].strip()
            parts = spec.split("-", 1)
            try:
                if len(parts) == 2:
                    if parts[0] == "" and parts[1] != "":
                        length = int(parts[1])
                        start = max(0, size - length)
                    elif parts[0] != "":
                        start = int(parts[0])
                        end = int(parts[1]) if parts[1] != "" else size - 1
                    else:
                        raise ValueError("empty range")
                    if start < 0 or start >= size or end < start:
                        raise ValueError("out of range")
                    end = min(end, size - 1)
                    status = 206
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return

        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if not send_body:
            return
        try:
            with MUSIC_FILE.open("rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_HEAD(self):
        if urlparse(self.path).path == "/music.mp3":
            self._send_music(send_body=False)
        else:
            self.send_error(404)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", (ROOT / "index.html").read_bytes())
        elif u.path == "/music.mp3":
            self._send_music(send_body=True)
        elif u.path == "/frame":
            qs = parse_qs(u.query)
            after = int(qs.get("after", ["0"])[0])
            seq, png = ENGINE.get_frame(after)
            if not png:
                self._send(204, "image/png", b"")
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(png)))
            self.send_header("X-Frame-Seq", str(seq))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(png)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/start":
            ENGINE.start(reset=True)
            self._send(200, "application/json", b'{"ok":true}')
        elif self.path == "/replay":
            ENGINE.start(reset=True)
            self._send(200, "application/json", b'{"ok":true}')
        elif self.path == "/pause":
            p = ENGINE.toggle_pause()
            self._send(200, "application/json", f'{{"paused":{str(p).lower()}}}'.encode())
        elif self.path == "/stop":
            ENGINE.stop()
            self._send(200, "application/json", b'{"ok":true}')
        else:
            self.send_error(404)


if __name__ == "__main__":
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}/"
    threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    print(f"Serving {url} (Ctrl+C to stop)")
    srv.serve_forever()
