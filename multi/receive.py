"""Run on the memory donor. Save only the private compute node's test reports."""
import socketserver
import sys
import time


class Report(socketserver.StreamRequestHandler):
    def handle(self):
        if self.client_address[0] != "172.29.174.1":
            return
        self.request.settimeout(3)
        data = self.rfile.readline(512)
        if not data.endswith(b"\n") or not data[:-1].isascii():
            return
        line = data[:-1].decode("ascii")
        if not line.isprintable():
            return
        print(line, flush=True)
        if line in ("apps-finished", "kernel-error"):
            self.server.done = True


if __name__ == "__main__":
    deadline = time.monotonic() + 600
    with socketserver.TCPServer(("172.29.174.2", 19400), Report) as server:
        server.timeout = 5
        server.done = False
        while not server.done and time.monotonic() < deadline:
            server.handle_request()
        if not server.done:
            sys.exit("Timed out before application completion")
