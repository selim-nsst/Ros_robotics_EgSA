#!/usr/bin/env python3
import argparse
import socket
import threading
import time

import serial


class SerialTcpBridge:
    def __init__(self, serial_port, baud, host, tcp_port):
        self.serial_port = serial_port
        self.baud = baud
        self.host = host
        self.tcp_port = tcp_port
        self.client = None
        self.client_lock = threading.Lock()
        self.running = True

        self.serial = serial.Serial(serial_port, baud, timeout=0.2)
        time.sleep(2.0)
        self.serial.reset_input_buffer()

    def start(self):
        threading.Thread(target=self.serial_to_tcp_loop, daemon=True).start()

        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((self.host, self.tcp_port))
        server.listen(1)
        print(f"Rover bridge listening on {self.host}:{self.tcp_port}")
        print(f"Arduino serial: {self.serial_port} at {self.baud} baud")

        while self.running:
            conn, addr = server.accept()
            print(f"ROS laptop connected from {addr[0]}:{addr[1]}")
            with self.client_lock:
                if self.client:
                    self.client.close()
                self.client = conn
            threading.Thread(target=self.tcp_to_serial_loop, args=(conn,), daemon=True).start()

    def serial_to_tcp_loop(self):
        while self.running:
            try:
                line = self.serial.readline()
            except serial.SerialException as exc:
                print(f"Serial read error: {exc}")
                time.sleep(0.5)
                continue

            if not line:
                continue

            with self.client_lock:
                client = self.client

            if client:
                try:
                    client.sendall(line)
                except OSError:
                    with self.client_lock:
                        if self.client is client:
                            self.client = None

    def tcp_to_serial_loop(self, conn):
        buffer = b""
        while self.running:
            try:
                data = conn.recv(128)
            except OSError:
                break
            if not data:
                break

            buffer += data
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                packet = line.strip() + b"\n"
                try:
                    self.serial.write(packet)
                except serial.SerialException as exc:
                    print(f"Serial write error: {exc}")

        print("ROS laptop disconnected")
        try:
            conn.close()
        except OSError:
            pass
        with self.client_lock:
            if self.client is conn:
                self.client = None
        try:
            self.serial.write(b"S\n")
        except serial.SerialException:
            pass


def main():
    parser = argparse.ArgumentParser(description="Raspbian serial-to-TCP bridge for rover ROS control.")
    parser.add_argument("--serial-port", default="/dev/ttyACM0")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--tcp-port", type=int, default=8766)
    args = parser.parse_args()

    bridge = SerialTcpBridge(args.serial_port, args.baud, args.host, args.tcp_port)
    bridge.start()


if __name__ == "__main__":
    main()
