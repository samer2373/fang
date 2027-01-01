"""A WebSocket client for the tests, spoken by hand."""
import os, socket, struct
KEY = "Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nUpgrade: websocket\r\n"
class WS:
    def __init__(self, port, path, extra="", first=b"", host="x.org:80"):
        self.s = socket.create_connection(("127.0.0.1", port)); self.s.settimeout(20); self.s.setsockopt(6, 1, 1); self.b = b""
        self.s.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nConnection: Upgrade\r\n{KEY}{extra}\r\n".encode() + first)
        while b"\r\n\r\n" not in self.b: self.more()
        self.head, self.b = self.b.split(b"\r\n\r\n", 1)
    def more(self):
        d = self.s.recv(1 << 20)
        if not d: raise EOFError
        self.b += d
    def need(self, n):
        while len(self.b) < n: self.more()
    def frame(self):
        self.need(2); n = self.b[1]; at = 2
        if n == 126: self.need(4); n = struct.unpack(">H", self.b[2:4])[0]; at = 4
        elif n == 127: self.need(10); n = struct.unpack(">Q", self.b[2:10])[0]; at = 10
        self.need(at + n); r = self.b[0], self.b[at:at + n]; self.b = self.b[at + n:]; return r
    def send(self, *a, **k): self.s.sendall(frame(*a, **k))
    def end(self):
        try: self.more(); return False
        except (EOFError, ConnectionResetError): return True
def frame(data, kind=1, last=True, masked=True, extra=0):
    if isinstance(data, str): data = data.encode()
    n = len(data); m = os.urandom(4)
    h = bytes([kind | (128 if last else 0) | extra, (128 if masked else 0) | (n if n < 126 else 126 if n < 65536 else 127)]) + (b"" if n < 126 else struct.pack(">H", n) if n < 65536 else struct.pack(">Q", n))
    if not masked: return h + data
    pad = (m * (n // 4 + 1))[:n]
    return h + m + (int.from_bytes(data, "big") ^ int.from_bytes(pad, "big")).to_bytes(n, "big")
def code(f): return f[0] == 0x88 and struct.unpack(">H", f[1][:2])[0]
