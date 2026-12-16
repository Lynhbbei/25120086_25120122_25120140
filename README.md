# LAN Chat & File Sharing (P2P Console — Python 3)

Ứng dụng chat và truyền tệp tin nội bộ qua mạng LAN/Wi-Fi trên giao diện dòng lệnh (Console), xây dựng bằng Python 3 theo kiến trúc **Peer-to-Peer (P2P)** không cần máy chủ trung tâm:
- **UDP Broadcast (port `9999`):** Tự động khám phá bạn chat trong LAN (gửi `HELLO` mỗi 3 giây, timeout xóa peer im lặng sau 10 giây) và cập nhật trạng thái `online`/`away`.
- **TCP Socket:** Chat 2 chiều bất đồng bộ đa peer, bộ đếm tin chưa đọc (`unread`), đóng khung thông điệp (`Framing`) hỗ trợ tiếng Việt UTF-8, và truyền tệp tin nhị phân đa luồng song song không chặn chat.

---

## 1. Thông tin nhóm thực hiện (Lớp 25CTT2)

| Thành viên | MSSV | Vai trò | File phụ trách |
| :--- | :--- | :--- | :--- |
| **Bùi Hoàng Linh** | 25120086 | TV1 — Hạ tầng, Protocol & UDP Discovery | `shared_state.py`, `protocol.py`, `udp_discovery.py` |
| **Lê Huỳnh Gia Phú** | 25120122 | TV2 — TCP Chat P2P đa luồng | `tcp_chat.py` |
| **Trần Văn Thiết** | 25120140 | TV3 — Console UI, File Transfer & Tích hợp | `ui_console.py`, `file_transfer.py`, `lanchat.py` |

---

## 2. Yêu cầu môi trường & Cài đặt

- **Python:** Phiên bản **3.9 trở lên** (chỉ sử dụng thư viện chuẩn: `socket`, `threading`, `argparse`, `dataclasses`, `os`, `sys`, `time`, `msvcrt`/`termios` — **không cần cài đặt thêm thư viện ngoài**).
- Kiểm tra phiên bản Python:
  ```bash
  python --version
  ```

---

## 3. Cấu trúc mã nguồn

```text
25120086_25120122_25120140/
├── lanchat.py          # Điểm chạy chính, đọc tham số CLI, khởi chạy luồng và điều phối lệnh
├── shared_state.py     # PeerInfo, SharedState (peers_lock, chat_lock, screen_lock, stop_event)
├── protocol.py         # TCP Framing & Helpers: send_all, recv_all, recv_until, pack_chat_msg, pack_file_header, connect_to_peer
├── udp_discovery.py    # UDP socket broadcast/listener, kiểm tra timeout 10s, lệnh /list và /status
├── tcp_chat.py         # TCP acceptor, receiver đa luồng (PEER/FPEER/MSG/FILE/BYE), /chat, /leave, unread
├── ui_console.py       # Console UI không vỡ dòng (\r\033[K + đọc phím đơn + show_message an toàn luồng)
├── file_transfer.py    # Truyền file đa luồng (FPEER| + chunk 8KB + %) và nhận file vào downloads/
├── .gitignore          # Bỏ qua __pycache__/, *.pyc, downloads/, .venv/
└── README.md           # Tài liệu hướng dẫn cài đặt, chạy và kiểm thử
```

---

## 4. Hướng dẫn chạy chương trình

### Trường hợp A: Chạy nhiều cửa sổ trên cùng 1 máy tính (Test cục bộ)
Mở 3 cửa sổ Terminal/PowerShell trong thư mục dự án, đặt `--name` và `--port` khác nhau, dùng `--bcast 127.255.255.255`:

```bash
# Terminal 1 (Linh)
python lanchat.py --name Linh --port 5001 --bcast 127.255.255.255

# Terminal 2 (Phú)
python lanchat.py --name Phu --port 5002 --bcast 127.255.255.255

# Terminal 3 (Thiết)
python lanchat.py --name Thiet --port 5003 --bcast 127.255.255.255
```

### Trường hợp B: Chạy trên 2–3 máy tính cùng mạng LAN / Wi-Fi
Mỗi máy **bắt buộc** dùng `--name` khác nhau (mặc định `--bcast` là `255.255.255.255`, `--udp-port` là `9999`):

```bash
# Máy 1
python lanchat.py --name Linh --port 5000

# Máy 2
python lanchat.py --name Phu --port 5000

# Máy 3
python lanchat.py --name Thiet --port 5000
```

> **Lưu ý Windows Firewall:** Nếu 2 máy trên cùng Wi-Fi không thấy nhau, hãy cho phép Python đi qua Windows Firewall hoặc chạy PowerShell bằng quyền **Administrator**:
> ```powershell
> New-NetFirewallRule -DisplayName "LANChat_Python" -Direction Inbound -Program (Get-Command python).Source -Profile Any -Action Allow
> ```

### Tham số dòng lệnh (`lanchat.py`)
| Tham số | Mặc định | Ý nghĩa |
| :--- | :--- | :--- |
| `--name` | `User1` | Tên hiển thị của peer (duy nhất trong mạng) |
| `--port` | `5000` | Cổng TCP lắng nghe kết nối chat & nhận file |
| `--bcast` | `255.255.255.255` | Địa chỉ gửi gói UDP broadcast (`127.255.255.255` khi test 1 máy) |
| `--udp-port` | `9999` | Cổng UDP dùng cho Peer Discovery |

---

## 5. Danh sách lệnh trong ứng dụng

| Lệnh | Chức năng |
| :--- | :--- |
| `/list` | Hiển thị danh sách người dùng đang online (số thứ tự, tên, IP:port, trạng thái) |
| `/chat <name\|number>` | Mở cuộc trò chuyện với peer theo tên hoặc số thứ tự trong `/list` |
| `<nội dung>` | Gửi tin nhắn văn bản (UTF-8) tới người đang chat hiện tại |
| `/send <file>` | Gửi tệp tin tới người đang chat hiện tại (chạy luồng & kết nối riêng, hiện `%`) |
| `/leave` | Đóng cuộc trò chuyện hiện tại (gửi `BYE\|`) và quay về trạng thái chờ |
| `/status <online\|away>` | Đổi trạng thái bản thân và phát qua UDP broadcast |
| `/help` | Hiển thị bảng hướng dẫn các lệnh |
| `/quit` | Đóng các kết nối đang mở và thoát chương trình |

---

## 6. Định dạng giao thức (Protocol Format)

- **UDP Discovery (Port `9999`):** `HELLO|<name>|<tcp_port>|<status>`
- **TCP Chat:**
  - Định danh khi mở kết nối chat: `PEER|<my_name>|`
  - Tin nhắn văn bản: `MSG|<len_bytes>|<utf8_text>`
  - Ngắt kết nối lịch sự: `BYE|`
- **TCP File Transfer (kết nối riêng):**
  - Định danh kết nối file (tránh ghi đè socket chat): `FPEER|<my_name>|`
  - Header & dữ liệu file: `FILE|<filename>|<size_in_bytes>|<raw_bytes>`

---

## 7. Kịch bản kiểm thử đề xuất

1. **UDP Discovery & Trạng thái:** Khởi chạy 3 instance; sau tối đa 3 giây cả 3 tự hiện online; thử `/status away` và `/list` để kiểm tra đồng bộ trạng thái.
2. **Chat đa peer & UI không vỡ dòng:** Peer A `/chat` với Peer B. Khi A đang gõ dở câu chưa bấm Enter, cho B gửi tin nhắn tới để kiểm chứng dòng đang gõ của A vẫn được giữ nguyên. Cho Peer C nhắn tới A để kiểm tra thông báo `[*] New message from ... (N unread)`.
3. **Truyền đa dạng tệp tin song song chat:** Gọi `/send <đường_dẫn_file>` với file rỗng `0 bytes` (vd `text.txt`), file tài liệu/ảnh (~vài trăm KB – vài MB) hoặc video (~10 MB+); trong lúc tiến độ `%` đang chạy, hai bên vẫn nhắn tin qua lại bình thường. Kiểm tra file lưu đúng kích thước trong thư mục `downloads/`.
4. **Kiểm thử xử lý lỗi & Vòng đời kết nối:**
   - Gõ lệnh không hợp lệ (vd `/abc`) hoặc thiếu tham số (`/chat`, `/send`).
   - Gửi tệp không tồn tại (`/send missing.pdf`).
   - Thoát một peer (`/quit` hoặc `Ctrl+C`), thử `/chat` tới peer đó và quan sát thông báo ngắt kết nối TCP cùng cơ chế xóa peer sau `10s` timeout UDP.
   - *(Ghi chú: khi test trên cùng 1 máy loopback `127.0.0.1`, truyền file qua RAM rất nhanh nên khó bấm ngắt bằng tay; nếu muốn test thực tế ca ngắt giữa lúc đang gửi file để xóa file tải dở, có thể test qua Wi-Fi giữa 2 máy với file dung lượng lớn hoặc dùng script đóng socket giữa chừng).*
