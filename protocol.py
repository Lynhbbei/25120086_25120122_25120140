from __future__ import annotations
import socket
 
def send_all(sock: socket.socket, data: bytes) -> bool:
    try:
        sock.sendall(data)
        return True
    except OSError:
        return False
 
def recv_all(sock: socket.socket, length: int) -> bytes | None:
    buf = bytearray()
    while len(buf) < length:
        try:
            chunk = sock.recv(length - len(buf))
        except OSError:
            return None
        if not chunk:  
            return None
        buf.extend(chunk)
    return bytes(buf)
 
def recv_until(sock: socket.socket, delim: bytes = b"|", max_len: int = 256) -> str | None:
    buf = bytearray()
    while len(buf) < max_len:
        try:
            ch = sock.recv(1)
        except OSError:
            return None
        if not ch:
            return None
        if ch == delim:
            return buf.decode("utf-8", errors="replace")
        buf.extend(ch)
    return None  
 
def pack_chat_msg(text: str) -> bytes:
    payload = text.encode("utf-8")
    return f"MSG|{len(payload)}|".encode("utf-8") + payload
 
def pack_file_header(filename: str, size: int) -> bytes:
    return f"FILE|{filename}|{size}|".encode("utf-8")
 
def connect_to_peer(ip: str, port: int, timeout: float = 5.0) -> socket.socket | None:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.settimeout(timeout)
        s.connect((ip, port))
        s.settimeout(None)  
        return s
    except OSError:
        s.close()
        return None
