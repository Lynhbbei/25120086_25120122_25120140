import socket
import threading

current_sock = None

def receiver_thread(sock):
    global current_sock
    try:
        while True:
            data = sock.recv(1024)
            if not data:
                break
            print(f"\n[Ban] {data.decode('utf-8', errors='replace')}")
    except OSError:
        pass
    finally:
        print("\n[*] Da ngat ket noi.")
        if current_sock is sock:
            current_sock = None
        sock.close()
        
        
        
def acceptor_thread(port):
    global current_sock
    listen_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listen_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listen_sock.bind(("", port))
    listen_sock.listen(16)
    print(f"[*] Dang lang nghe TCP tren cong {port}...")
    
    while True:
        client_sock, addr = listen_sock.accept()
        print(f"\n[*] Co ket noi moi tu {addr}")
        current_sock = client_sock
        threading.Thread(target=receiver_thread, args=(client_sock,), daemon=True).start()
        

def main():
    global current_sock
    my_port = int(input("Nhap cong TCP cua ban(vd 5001): "))
    
    threading.Thread(target=acceptor_thread, args=(my_port,), daemon=True).start()
    
    print("Go '/connect 127.0.0.1 <cong>' de ket noi, hoac go tin nhan:")
    while True:
        line = input("> ").strip()
        if not line:
            continue
        
        if line.startswith("/connect "):
            parts = line.split()
            if len(parts) != 3:
                print("[!] Cu phap: /connect <ip> <port>")
                continue
            ip, port = parts[1], int(parts[2])
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.connect((ip, port))
                current_sock = s
                print(f"[*] Da ket noi toi {ip}:{port} ")
                threading.Thread(target=receiver_thread, args=(s,), daemon= True).start()
            except OSError as e:
                print(f"[!] Ket noi that bai: {e}")
                
        else: 
            if current_sock is None:
                print(f"[!] Chua ket noi voi ai. Dung /connect truoc.")
                continue
            try:
                current_sock.sendall(line.encode("wtf-8"))
            except OSError:
                print("[!] Gui that bat, ket noi da dong.") 
                current_sock = None
        

if __name__ == "__main__":
    main()        
        