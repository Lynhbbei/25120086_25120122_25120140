from __future__ import annotations
from dataclasses import dataclass
import socket
import threading
 
@dataclass
class PeerInfo:
    name: str
    ip: str
    tcp_port: int = 5000
    status: str = "online"  
    last_seen: float = 0.0  
 
class SharedState:
    def __init__(self, my_name: str, my_tcp_port: int = 5000,
                 udp_port: int = 9999, bcast_ip: str = "255.255.255.255"):
        self.my_name = my_name
        self.my_tcp_port = my_tcp_port
        self.udp_port = udp_port
        self.bcast_ip = bcast_ip
        self.my_status = "online"
        self.stop_event = threading.Event() 
 
        self.peers_lock = threading.Lock()
        self.online_peers: dict[str, PeerInfo] = {} 
        self.ordered_peer_names: list[str] = []    
 
        self.chat_lock = threading.Lock()
        self.current_partner: str = ""                
        self.active_conns: dict[str, socket.socket] = {}  
        self.chat_histories: dict[str, list[str]] = {}
        self.unread_counts: dict[str, int] = {}
 
        self.screen_lock = threading.Lock()
        self.input_buffer: str = ""        