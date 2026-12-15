# ui_console.py - Giao diện Console không vỡ dòng (TV3, dựa trên option_b_manual_redraw.py)
from __future__ import annotations
import os
import sys
from shared_state import SharedState
 
PROMPT = "> "
CLEAR_LINE = "\r\033[K"  # Về đầu dòng + xóa tới cuối dòng
 
if os.name == "nt":
    import msvcrt
 
    def setup_console():
        os.system("")  # Bật hỗ trợ ANSI escape code trên Windows Console
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        return None
 
    def restore_terminal(_old):
        pass
 
    def read_single_key():
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):  # Phím mũi tên / F1..F12 gửi 2 mã
            msvcrt.getwch()          # Đọc bỏ mã thứ 2
            return None
        return ch
else:
    import termios
    import tty
 
    def setup_console():
        old = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin.fileno())
        return old
 
    def restore_terminal(old):
        if old is not None:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
 
    def read_single_key():
        ch = sys.stdin.read(1)
        if ch == "\x1b":  # Bỏ qua phím mũi tên ESC [ A
            sys.stdin.read(2)
            return None
        return ch

# Thêm tiếp vào cuối file ui_console.py:
def show_message(state: SharedState, line: str) -> None:
    """In thông báo phía trên dòng nhập, sau đó vẽ lại '> ' + chữ đang gõ."""
    with state.screen_lock:
        sys.stdout.write(CLEAR_LINE)
        sys.stdout.write(line + "\n")
        sys.stdout.write(PROMPT + state.input_buffer)
        sys.stdout.flush()
 
# (Tùy chọn nâng cao theo option_a_prompt_toolkit.py: nếu cài 'pip install prompt_toolkit',
#  nhóm có thể dùng PromptSession + with patch_stdout(): thay cho read_single_key() ở lanchat.py,
#  giúp gõ tiếng Việt có dấu / di chuyển con trỏ trái phải tự nhiên hơn trên Windows.)
