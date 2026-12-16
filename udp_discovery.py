from __future__ import annotations
import socket
import time
from shared_state import PeerInfo, SharedState
from ui_console import show_message

#UDP socket ho tro Broadcast nhieu instance
def create_udp_socket(udp_port: int) -> socket.socket:
    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) 
    #nhieu process cung bind port 9999
    udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):  
        try:
            udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except OSError:
            pass
    #socket gui UDP Broadcast
    udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    #Bind vao cac card mang tai cong udp_port
    udp_sock.bind(("", udp_port))
    return udp_sock

#Luong udp broadcast - gui HELLO moi 3s
def udp_broadcaster_thread(state: SharedState, udp_sock: socket.socket) -> None:
    while not state.stop_event.is_set():
        with state.peers_lock:
            status_copy = state.my_status
        msg = f"HELLO|{state.my_name}|{state.my_tcp_port}|{status_copy}".encode("utf-8")
        try:
            udp_sock.sendto(msg, (state.bcast_ip, state.udp_port))
        except OSError:
            if state.stop_event.is_set():
                break
        #Cho 3s, neu /quit kich hoat stop_event thi thoat
        if state.stop_event.wait(3.0):
            break

#nghe udp broadcast - ktra 10s
def udp_listener_thread(state: SharedState, udp_sock:socket.socket) -> None:
    while not state.stop_event.is_set():
        try:
            data, addr = udp_sock.recvfrom(1024)
        except OSError:
            if state.stop_event.is_set():
                break
            continue
        msg = data.decode("utf-8", errors="replace")
        parts = msg.split("|")
        if len(parts) != 4 or parts[0] != "HELLO":
            continue
        p_name = parts[1].strip()
        p_status = parts[3].strip()
        if not p_name:
            continue
        if p_status not in ("online", "away"):
            p_status = "online"
        try:
            p_port = int(parts[2])
        except ValueError:
            continue
        if not (1 <= p_port <= 65535):
            continue
        if p_name == state.my_name and p_port == state.my_tcp_port:
            continue
 
        peer_ip = addr[0]
        now = time.monotonic()
        is_new = False
        status_changed = False
        with state.peers_lock:
            info = state.online_peers.get(p_name)
            if info is None:
                state.online_peers[p_name] = PeerInfo(
                    name=p_name, ip=peer_ip, tcp_port=p_port, status=p_status, last_seen=now
                )
                is_new = True
            else:
                if info.status != p_status:
                    status_changed = True
                info.ip = peer_ip
                info.tcp_port = p_port
                info.status = p_status
                info.last_seen = now
        if is_new:
            show_message(state, f"[*] {p_name} ({peer_ip}:{p_port}) da online.")
        elif status_changed:
            show_message(state, f"[*] {p_name} doi trang thai thanh {p_status}.")
 
def udp_timeout_thread(state: SharedState) -> None:
    while not state.stop_event.wait(2.0):
        now = time.monotonic()
        removed = []
        with state.peers_lock:
            for name in list(state.online_peers.keys()):
                if now - state.online_peers[name].last_seen > 10.0:
                    removed.append(name)
                    del state.online_peers[name]
        for name in removed:
            show_message(state, f"[*] {name} da offline (timeout 10s).")

#cai dat lenh /list
def cmd_list(state: SharedState) -> None:
    with state.peers_lock:
        state.ordered_peer_names.clear()
        if not state.online_peers:
            out = "[*] Chua co ai online."
        else:
            lines = []
            for idx, name in enumerate(sorted(state.online_peers.keys()), start=1):
                p = state.online_peers[name]
                state.ordered_peer_names.append(p.name)
                lines.append(f"  {idx}. {p.name} ({p.ip}:{p.tcp_port})  {p.status}")
            out = "\n".join(lines)
    show_message(state, out)

#cai dat lenh /status
def cmd_status(state: SharedState, new_status: str) -> None:
    if new_status not in ("online", "away"):
        show_message(state, "[!] Dung cu phap: /status <online|away>")
        return
    with state.peers_lock:
        state.my_status = new_status
    show_message(state, f"[*] Trang thai cua ban da doi thanh: {new_status}")
