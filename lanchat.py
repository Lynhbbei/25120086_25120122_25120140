# lanchat.py - Điểm chạy chính tích hợp 3 thành viên (TV3)
from __future__ import annotations
import argparse
import sys
import threading
from file_transfer import cmd_send_file
from shared_state import SharedState
from tcp_chat import close_all_conns, cmd_chat, cmd_leave, cmd_send_text, create_tcp_listen_socket, tcp_acceptor_thread
from udp_discovery import cmd_list, cmd_status, create_udp_socket, udp_broadcaster_thread, udp_listener_thread, udp_timeout_thread
from ui_console import CLEAR_LINE, PROMPT, read_single_key, restore_terminal, setup_console, show_message
 
def print_help(state: SharedState) -> None:
    show_message(state,
        "--- Danh sach lenh ---\n"
        "  /list                 Xem danh sach nguoi online\n"
        "  /chat <name|number>   Bat dau chat voi 1 nguoi\n"
        "  /send <file>          Gui file cho nguoi dang chat\n"
        "  /leave                Thoat cuoc chat hien tai\n"
        "  /status <online|away> Doi trang thai cua ban\n"
        "  /help                 Hien tro giup\n"
        "  /quit                 Thoat chuong trinh")
 
def dispatch_line(state: SharedState, raw_line: str) -> None:
    line = raw_line.strip()
    if not line:
        return
    if not line.startswith("/"):
        cmd_send_text(state, raw_line)
        return
    if line == "/list":
        cmd_list(state)
    elif line == "/help":
        print_help(state)
    elif line == "/leave":
        cmd_leave(state)
    elif line == "/quit":
        state.stop_event.set()
    elif line == "/chat":
        show_message(state, "[!] Cu phap: /chat <name|number>")
    elif line == "/send":
        show_message(state, "[!] Cu phap: /send <duong_dan_file>")
    elif line == "/status":
        show_message(state, "[!] Cu phap: /status <online|away>")
    elif line.startswith("/chat "):
        cmd_chat(state, line[6:].strip())
    elif line.startswith("/send "):
        cmd_send_file(state, line[6:].strip())
    elif line.startswith("/status "):
        cmd_status(state, line[8:].strip())
    else:
        show_message(state, "[!] Lenh khong hop le. Go /help de xem danh sach lenh.")
 
def main() -> None:
    p = argparse.ArgumentParser(description="LAN Chat & File Sharing (P2P)")
    p.add_argument("--name", default="User1", help="Ten hien thi cua ban (duy nhat)")
    p.add_argument("--port", type=int, default=5000, help="Cong TCP lang nghe")
    p.add_argument("--bcast", default="255.255.255.255", help="Dia chi UDP broadcast")
    p.add_argument("--udp-port", type=int, default=9999, help="Cong UDP discovery")
    args = p.parse_args()
 
    state = SharedState(args.name, args.port, args.udp_port, args.bcast)
    try:
        udp_sock = create_udp_socket(state.udp_port)
        tcp_listen = create_tcp_listen_socket(state.my_tcp_port)
    except OSError as e:
        print(f"[!] Khoi tao socket that bai (kiem tra cong {state.my_tcp_port}): {e}")
        return
 
    print(f"[*] Name: {state.my_name} | Listening on TCP port {state.my_tcp_port}")
    print(f"[*] Broadcasting presence on UDP port {state.udp_port} -> {state.bcast_ip}")
    old_settings = setup_console()
 
    threading.Thread(target=udp_broadcaster_thread, args=(state, udp_sock), daemon=True).start()
    threading.Thread(target=udp_listener_thread, args=(state, udp_sock), daemon=True).start()
    threading.Thread(target=udp_timeout_thread, args=(state,), daemon=True).start()
    threading.Thread(target=tcp_acceptor_thread, args=(state, tcp_listen), daemon=True).start()
 
    sys.stdout.write(PROMPT)
    sys.stdout.flush()
    try:
        while not state.stop_event.is_set():
            ch = read_single_key()
            if ch is None:
                continue
            entered = None
            with state.screen_lock:
                if ch in ("\r", "\n"):
                    entered = state.input_buffer
                    state.input_buffer = ""
                    sys.stdout.write(CLEAR_LINE + PROMPT)
                elif ch in ("\b", "\x7f"):
                    if state.input_buffer:
                        state.input_buffer = state.input_buffer[:-1]
                        sys.stdout.write("\b \b")
                elif ch == "\x03":  # Ctrl+C
                    state.stop_event.set()
                    break
                elif ch.isprintable():
                    state.input_buffer += ch
                    sys.stdout.write(ch)
                sys.stdout.flush()
            if entered is not None:
                dispatch_line(state, entered)
    finally:
        state.stop_event.set()
        close_all_conns(state)
        for s in (udp_sock, tcp_listen):
            try:
                s.close()
            except OSError:
                pass
        restore_terminal(old_settings)
        print("\n[*] Da thoat chuong trinh.")
 
if __name__ == "__main__":
    main()
