from __future__ import annotations

import socket
import threading

from file_transfer import handle_incoming_file
from protocol import connect_to_peer, pack_chat_msg, recv_all, recv_until, send_all
from shared_state import SharedState
from ui_console import show_message


def create_tcp_listen_socket(port: int) -> socket.socket:
    listen_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listen_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listen_sock.bind(("", port))
    listen_sock.listen(16)
    return listen_sock


def tcp_acceptor_thread(state: SharedState, listen_sock: socket.socket) -> None:
    while not state.stop_event.is_set():
        try:
            client_sock, _ = listen_sock.accept()
        except OSError:
            if state.stop_event.is_set():
                break
            continue
        threading.Thread(
            target=tcp_receiver_thread, args=(state, client_sock, ""), daemon=True
        ).start()


def handle_incoming_msg(state: SharedState, peer_name: str, text: str) -> None:
    line = f"[{peer_name}] {text}"
    is_current = False
    unread = 0
    with state.chat_lock:
        state.chat_histories.setdefault(peer_name, []).append(line)
        if state.current_partner == peer_name:
            is_current = True
        else:
            unread = state.unread_counts.get(peer_name, 0) + 1
            state.unread_counts[peer_name] = unread
    if is_current:
        show_message(state, line)
    else:
        show_message(state, f"[*] New message from {peer_name} ({unread} unread)")


def tcp_receiver_thread(state: SharedState, sock: socket.socket, peer_name: str = "") -> None:
    is_file_conn = False
    try:
        while not state.stop_event.is_set():
            cmd = recv_until(sock, b"|", 32)
            if cmd is None:
                break
            if cmd == "PEER":
                name_buf = recv_until(sock, b"|", 64)
                if not name_buf:
                    break
                peer_name = name_buf
                with state.chat_lock:
                    state.active_conns[peer_name] = sock
            elif cmd == "FPEER":
                name_buf = recv_until(sock, b"|", 64)
                if not name_buf:
                    break
                peer_name = name_buf
                is_file_conn = True
            elif cmd == "MSG":
                len_str = recv_until(sock, b"|", 16)
                if len_str is None:
                    break
                try:
                    msg_len = int(len_str)
                except ValueError:
                    break
                if msg_len < 0 or msg_len > 1048576:
                    break
                body_bytes = recv_all(sock, msg_len) if msg_len > 0 else b""
                if body_bytes is None:
                    break
                text = body_bytes.decode("utf-8", errors="replace")
                handle_incoming_msg(state, peer_name or "Unknown", text)
            elif cmd == "FILE":
                is_file_conn = True
                handle_incoming_file(state, sock, peer_name or "Unknown")
                break
            elif cmd == "BYE":
                break
    finally:
        try:
            sock.close()
        except OSError:
            pass
        if not is_file_conn and peer_name:
            was_current = False
            with state.chat_lock:
                if state.active_conns.get(peer_name) is sock:
                    del state.active_conns[peer_name]
                if state.current_partner == peer_name:
                    state.current_partner = ""
                    was_current = True
            if was_current and not state.stop_event.is_set():
                show_message(state, f"[*] {peer_name} da ngat ket noi. Quay ve menu chinh.")


def cmd_chat(state: SharedState, target: str) -> None:
    if not target:
        show_message(state, "[!] Cu phap: /chat <name|number>")
        return
    info = None
    with state.peers_lock:
        lookup_name = target
        if target.isdigit():
            idx = int(target) - 1
            if 0 <= idx < len(state.ordered_peer_names):
                lookup_name = state.ordered_peer_names[idx]
            else:
                lookup_name = ""
        info = state.online_peers.get(lookup_name)
    if info is None:
        show_message(state, f"[!] Khong tim thay user '{target}' dang online (go /list de xem).")
        return

    with state.chat_lock:
        existing = state.active_conns.get(info.name)
    if existing is None:
        s = connect_to_peer(info.ip, info.tcp_port)
        if s is None:
            show_message(state, f"[!] Ket noi TCP toi {info.name} that bai (peer co the da tat).")
            return
        hello_peer = f"PEER|{state.my_name}|".encode("utf-8")
        if not send_all(s, hello_peer):
            s.close()
            show_message(state, f"[!] Gui dinh danh toi {info.name} that bai.")
            return
        with state.chat_lock:
            state.active_conns[info.name] = s
        threading.Thread(
            target=tcp_receiver_thread, args=(state, s, info.name), daemon=True
        ).start()

    with state.chat_lock:
        state.current_partner = info.name
        state.unread_counts[info.name] = 0
        history = list(state.chat_histories.get(info.name, []))
    show_message(state, f"[*] Connected to {info.name} ({info.ip}:{info.tcp_port})")
    if history:
        show_message(state, "\n".join(history))


def cmd_send_text(state: SharedState, text: str) -> None:
    with state.chat_lock:
        partner = state.current_partner
        sock = state.active_conns.get(partner) if partner else None
    if not partner or sock is None:
        show_message(state, "[!] Ban chua chon nguoi chat. Hay dung /list roi /chat <name>.")
        return
    pkt = pack_chat_msg(text)
    if not send_all(sock, pkt):
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        with state.chat_lock:
            if state.active_conns.get(partner) is sock:
                del state.active_conns[partner]
            if state.current_partner == partner:
                state.current_partner = ""
        show_message(state, "[!] Gui tin nhan that bai, ket noi co the da dong.")
        return
    self_line = f"[{state.my_name}] {text}"
    with state.chat_lock:
        state.chat_histories.setdefault(partner, []).append(self_line)
    show_message(state, self_line)


def cmd_leave(state: SharedState) -> None:
    with state.chat_lock:
        partner = state.current_partner
        sock = state.active_conns.pop(partner, None) if partner else None
        state.current_partner = ""
    if not partner:
        show_message(state, "[*] Ban khong o trong cuoc tro chuyen nao.")
        return
    if sock is not None:
        send_all(sock, b"BYE|")
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
    show_message(state, f"[*] Da roi cuoc tro chuyen voi {partner}.")


def close_all_conns(state: SharedState) -> None:
    with state.chat_lock:
        socks = list(state.active_conns.values())
        state.active_conns.clear()
        state.current_partner = ""
    for s in socks:
        send_all(s, b"BYE|")
        try:
            s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
