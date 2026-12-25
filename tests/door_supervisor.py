"""A stand-in for the Supervisor, for smoke_door.sh: the network on port 80, where it asks for the key, and a Unix
socket, where it asks nobody. Every answer names the way the call came.

    python3 door_supervisor.py SOCKET KEY
"""

import os
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SOCKET, KEY = sys.argv[1], sys.argv[2]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        way = self.server.way
        status = 200
        # The door with a key of its own: the network takes only the Supervisor's.
        if way == "network" and self.headers.get("Authorization") != f"Bearer {KEY}":
            status = 401
        if status == 200 and self.headers.get("Upgrade") == "websocket":
            self.send_response(101)
            self.send_header("Upgrade", "websocket")
            self.send_header("Connection", "Upgrade")
            self.send_header("X-Way", way)
            self.end_headers()
            self.close_connection = True
            return
        self.send_response(status)
        self.send_header("X-Way", way)
        self.send_header("Content-Length", str(len(way)))
        self.end_headers()
        self.wfile.write(way.encode())

    def address_string(self):
        return self.server.way

    def log_message(self, *_args):
        pass


class Network(ThreadingHTTPServer):
    way = "network"


class Socket(ThreadingHTTPServer):
    way = "socket"
    address_family = socket.AF_UNIX

    def server_bind(self):
        if os.path.exists(self.server_address):
            os.unlink(self.server_address)
        self.socket.bind(self.server_address)
        os.chmod(self.server_address, 0o600)


threading.Thread(target=Socket(SOCKET, Handler).serve_forever, daemon=True).start()
Network(("0.0.0.0", 80), Handler).serve_forever()
