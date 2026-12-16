import socket
import threading

chat_lock = threading.Lock()
stop_event = threading.Event()

my_name = ""
active_conns = {}     
chat_histories = {}  
unread_counts = {}    
current_partner = "" 


# 1. HÀM ĐÓNG GÓI & ĐỌC TCP FRAMING 
def recv_until(sock: socket.socket, delim: bytes = b"|", max_len: int = 64):
    buf = bytearray()
    try:
        while len(buf) < max_len:
            ch = sock.recv(1)
            if not ch:
                return None
            if ch == delim:
                return buf.decode("utf-8", errors="replace")
            buf.extend(ch)
    except OSError:
        return None
    return None


def recv_all(sock: socket.socket, n: int):
    buf = bytearray()
    try:
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                return None
            buf.extend(chunk)
        return bytes(buf)
    except OSError:
        return None


def pack_chat_msg(text: str) -> bytes:
    body = text.encode("utf-8")
    return f"MSG|{len(body)}|".encode("utf-8") + body


def safe_send(sock: socket.socket, data: bytes) -> bool:
    try:
        sock.sendall(data)
        return True
    except OSError:
        return False


def safe_shutdown(sock: socket.socket) -> None:
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


# 2. XỬ LÝ TIN NHẮN ĐẾN & LUỒNG RECEIVER (PER CONNECTION) 
def handle_incoming_msg(peer_name: str, text: str) -> None:
    line = f"[{peer_name}] {text}"
    is_current = False
    unread = 0
    with chat_lock:
        chat_histories.setdefault(peer_name, []).append(line)
        if current_partner == peer_name:
            is_current = True
        else:
            unread = unread_counts.get(peer_name, 0) + 1
            unread_counts[peer_name] = unread

    if is_current:
        print(f"\n{line}")
    else:
        print(f"\n[*] New message from {peer_name} ({unread} unread)")


def receiver_thread(sock: socket.socket, peer_name: str = "") -> None:
    global current_partner
    is_file_conn = False
    try:
        while not stop_event.is_set():
            cmd = recv_until(sock, b"|", 32)
            if cmd is None:
                break

            if cmd == "PEER":
                name = recv_until(sock, b"|", 64)
                if not name:
                    break
                peer_name = name
                with chat_lock:
                    active_conns[peer_name] = sock
                print(f"\n[*] {peer_name} da ket noi chat voi ban.")

            elif cmd == "FPEER":
                name = recv_until(sock, b"|", 64)
                if not name:
                    break
                peer_name = name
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
                body = recv_all(sock, msg_len) if msg_len > 0 else b""
                if body is None:
                    break
                text = body.decode("utf-8", errors="replace")
                handle_incoming_msg(peer_name or "Unknown", text)

            elif cmd == "BYE":
                break
    finally:
        try:
            sock.close()
        except OSError:
            pass

        if not is_file_conn and peer_name:
            was_current = False
            with chat_lock:
                if active_conns.get(peer_name) is sock:
                    del active_conns[peer_name]
                if current_partner == peer_name:
                    current_partner = ""
                    was_current = True
            if was_current and not stop_event.is_set():
                print(f"\n[*] {peer_name} da ngat ket noi. Quay ve menu chinh.")


# 3. LUỒNG ACCEPTOR (LẮNG NGHE KẾT NỐI ĐẾN) 
def acceptor_thread(listen_sock: socket.socket) -> None:
    while not stop_event.is_set():
        try:
            client_sock, _ = listen_sock.accept()
        except OSError:
            if stop_event.is_set():
                break
            continue
        threading.Thread(
            target=receiver_thread, args=(client_sock, ""), daemon=True
        ).start()


# 4. CÁC LỆNH CỦA NGƯỜI DÙNG
def cmd_connect(name: str, ip: str, port: int) -> None:
    global current_partner
    if name == my_name:
        print("[!] Khong the tu ket noi voi chinh minh.")
        return

    with chat_lock:
        existing = active_conns.get(name)

    if existing is None:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(5.0)
            s.connect((ip, port))
            s.settimeout(None)
        except OSError as e:
            print(f"[!] Ket noi TCP toi {name} ({ip}:{port}) that bai: {e}")
            return

        if not safe_send(s, f"PEER|{my_name}|".encode("utf-8")):
            s.close()
            print(f"[!] Gui dinh danh toi {name} that bai.")
            return

        with chat_lock:
            active_conns[name] = s
        threading.Thread(
            target=receiver_thread, args=(s, name), daemon=True
        ).start()

    cmd_chat(name)


def cmd_chat(name: str) -> None:
    global current_partner
    with chat_lock:
        if name not in active_conns:
            print(f"[!] Chua co ket noi voi '{name}'. Dung: /connect {name} <ip> <port>")
            return
        current_partner = name
        unread_counts[name] = 0
        history = list(chat_histories.get(name, []))

    print(f"[*] Dang chat voi {name}")
    if history:
        print("\n".join(history))


def cmd_send_text(text: str) -> None:
    global current_partner
    with chat_lock:
        partner = current_partner
        sock = active_conns.get(partner) if partner else None

    if not partner or sock is None:
        print("[!] Ban chua chon nguoi chat. Dung /connect <ten> <ip> <port> hoac /chat <ten>.")
        return

    if not safe_send(sock, pack_chat_msg(text)):
        safe_shutdown(sock)
        with chat_lock:
            if active_conns.get(partner) is sock:
                del active_conns[partner]
            if current_partner == partner:
                current_partner = ""
        print("[!] Gui tin nhan that bai, ket noi co the da dong.")
        return

    self_line = f"[{my_name}] {text}"
    with chat_lock:
        chat_histories.setdefault(partner, []).append(self_line)
    print(self_line)


def cmd_leave() -> None:
    global current_partner
    with chat_lock:
        partner = current_partner
        sock = active_conns.pop(partner, None) if partner else None
        current_partner = ""

    if not partner:
        print("[*] Ban khong o trong cuoc tro chuyen nao.")
        return
    if sock is not None:
        safe_send(sock, b"BYE|")
        safe_shutdown(sock)  
    print(f"[*] Da roi cuoc tro chuyen voi {partner}.")


def close_all_conns() -> None:
    global current_partner
    with chat_lock:
        socks = list(active_conns.values())
        active_conns.clear()
        current_partner = ""
    for s in socks:
        safe_send(s, b"BYE|")
        safe_shutdown(s)


# 5. HÀM MAIN
def main() -> None:
    global my_name
    my_name = input("Nhap ten cua ban (vd Quan): ").strip() or "User"
    my_port = int(input("Nhap cong TCP (1024-65535, vd 5001): "))

    listen_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listen_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listen_sock.bind(("", my_port))
    listen_sock.listen(16)

    threading.Thread(
        target=acceptor_thread, args=(listen_sock,), daemon=True
    ).start()

    print(f"[*] {my_name} dang lang nghe tren cong {my_port}")
    print("Lenh: /connect <ten> <ip> <port> | /chat <ten> | /leave | /quit")

    try:
        while True:
            line = input("> ").strip()
            if not line:
                continue
            if line == "/quit":
                break
            elif line == "/leave":
                cmd_leave()
            elif line.startswith("/chat "):
                target = line[6:].strip()
                if not target:
                    print("[!] Cu phap: /chat <ten>")
                else:
                    cmd_chat(target)
            elif line.startswith("/connect "):
                parts = line.split()
                if len(parts) != 4:
                    print("[!] Cu phap: /connect <ten> <ip> <port>")
                    continue
                try:
                    cmd_connect(parts[1], parts[2], int(parts[3]))
                except ValueError:
                    print("[!] Port phai la so nguyen.")
            else:
                cmd_send_text(line)
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        stop_event.set()
        close_all_conns()
        try:
            listen_sock.close()
        except OSError:
            pass
        print("\n[*] Da thoat chuong trinh.")


if __name__ == "__main__":
    main()