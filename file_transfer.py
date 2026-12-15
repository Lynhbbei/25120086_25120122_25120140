# file_transfer.py (Phần 1: Gửi file đa luồng TCP có tiến độ %)
from __future__ import annotations
import os
import socket
import threading
from protocol import connect_to_peer, pack_file_header, recv_until, send_all
from shared_state import SharedState
from ui_console import show_message
 
def _clean_filename(raw_name: str) -> str:
    """Lấy tên file sạch (hỗ trợ cả đường dẫn Windows và Linux), chống Path Traversal."""
    name = os.path.basename(raw_name.replace("\\", "/"))
    if not name or name in (".", ".."):
        return "received_file.bin"
    return name
 
def file_sender_thread(state: SharedState, ip: str, port: int,
                       partner_name: str, filepath: str) -> None:
    if not os.path.isfile(filepath):
        show_message(state, f"[!] Khong tim thay file: {filepath}")
        return
    try:
        total_size = os.path.getsize(filepath)
    except OSError:
        show_message(state, f"[!] Khong doc duoc kich thuoc file: {filepath}")
        return
    filename = _clean_filename(filepath)
 
    fsock = connect_to_peer(ip, port)
    if fsock is None:
        show_message(state, f"[!] Khong ket noi duoc toi {partner_name} de gui file.")
        return
 
    try:
        hdr = f"FPEER|{state.my_name}|".encode("utf-8") + pack_file_header(filename, total_size)
        if not send_all(fsock, hdr):
            show_message(state, "[!] Loi khi gui header file.")
            return
        show_message(state, f"[*] Dang gui {filename} ({total_size} bytes)...")
 
        sent_bytes = 0
        next_milestone = 20
        ok = True
        with open(filepath, "rb") as fin:
            while sent_bytes < total_size:
                chunk = fin.read(8192)
                if not chunk:
                    ok = False
                    break
                if not send_all(fsock, chunk):
                    ok = False
                    break
                sent_bytes += len(chunk)
                if total_size > 0:
                    pct = (sent_bytes * 100) // total_size
                    if pct >= next_milestone and next_milestone < 100:
                        show_message(state, f"[*] Gui {filename}: {pct}%")
                        next_milestone += 20
        if ok and sent_bytes == total_size:
            show_message(state, f"[*] Gui xong {filename} (100% Done).")
        else:
            show_message(state, f"[!] Truyen file {filename} bi gian doan!")
    finally:
        try:
            fsock.close()
        except OSError:
            pass
 
def cmd_send_file(state: SharedState, filepath: str) -> None:
    if not filepath:
        show_message(state, "[!] Cu phap: /send <duong_dan_file>")
        return
    with state.chat_lock:
        partner = state.current_partner
    if not partner:
        show_message(state, "[!] Hay /chat <name> truoc khi gui file.")
        return
    with state.peers_lock:
        info = state.online_peers.get(partner)
    if info is None:
        show_message(state, f"[!] {partner} hien da offline.")
        return
    threading.Thread(
        target=file_sender_thread, args=(state, info.ip, info.tcp_port, partner, filepath), daemon=True
    ).start()

# Thêm tiếp vào file_transfer.py (Phần 2: Nhận file vào thư mục downloads/)
def handle_incoming_file(state: SharedState, sock: socket.socket, sender_name: str) -> None:
    raw_name = recv_until(sock, b"|", 260)
    size_str = recv_until(sock, b"|", 32)
    if raw_name is None or size_str is None:
        show_message(state, f"[!] Header file tu {sender_name} bi loi.")
        return
    try:
        file_size = int(size_str)
    except ValueError:
        return
    if file_size < 0:
        return
 
    safe_name = _clean_filename(raw_name)
    os.makedirs("downloads", exist_ok=True)
    save_path = os.path.join("downloads", safe_name)
    show_message(state, f"[*] Dang nhan file {safe_name} ({file_size} bytes) tu {sender_name}...")
 
    received = 0
    ok = True
    try:
        with open(save_path, "wb") as fout:
            while received < file_size:
                to_read = min(8192, file_size - received)
                try:
                    chunk = sock.recv(to_read)
                except OSError:
                    ok = False
                    break
                if not chunk:
                    ok = False
                    break
                fout.write(chunk)
                received += len(chunk)
    except OSError:
        ok = False
 
    # Khối 'with open' đã tự đóng file -> gọi os.remove() an toàn trên Windows
    if ok and received == file_size:
        show_message(state, f"[*] Da luu file thanh cong: downloads/{safe_name} (100%).")
    else:
        try:
            if os.path.exists(save_path):
                os.remove(save_path)
        except OSError:
            pass
        show_message(state, f"[!] Nhan file {safe_name} bi gian doan. Da xoa file tai do.")
