#!/usr/bin/env python3
"""Read-only DNS resolver probe: UDP and TCP separately, plus optional HTTP HEAD.

No configuration is changed. Exit 0 when every DNS probe answers, 1 when any
fails, 2 on usage errors or when no server was given.

Usage:
  dns-resolver-probe.py [--name example.com] [--timeout 3] [--port 53]
                        [--label LABEL=HOST]... [--http HOST:PORT]... [HOST...]

With no HOST and no --label, the nameservers in /etc/resolv.conf are used.
"""
import argparse
import http.client
import ipaddress
import os
import random
import socket
import ssl
import struct
import sys
from datetime import datetime, timezone


def build_query(name, qid):
    flags = 0x0100
    packet = struct.pack("!HHHHHH", qid, flags, 1, 0, 0, 0)
    for label in name.rstrip(".").split("."):
        if label:
            packet += bytes([len(label)]) + label.encode()
    return packet + b"\x00" + struct.pack("!HH", 1, 1)


def parse_response(data, qid):
    if len(data) < 12:
        return ("FAIL", "short response")
    rid, flags, _qd, ancount = struct.unpack("!HHHH", data[:8])
    if rid != qid:
        return ("FAIL", "id mismatch")
    rcode = flags & 0x000F
    return ("PASS" if rcode == 0 and ancount > 0 else "FAIL",
            f"rcode={rcode} answers={ancount}")


def probe_dns(host, port, name, timeout, use_tcp):
    transport = "tcp" if use_tcp else "udp"
    qid = random.randint(0, 65535)
    query = build_query(name, qid)
    try:
        is_ipv6 = ipaddress.ip_address(host).version == 6
    except ValueError:
        is_ipv6 = False
    family = socket.AF_INET6 if is_ipv6 else socket.AF_INET
    address = (host, port, 0, 0) if is_ipv6 else (host, port)
    try:
        if use_tcp:
            with socket.create_connection((host, port), timeout=timeout) as sock:
                sock.settimeout(timeout)
                sock.sendall(struct.pack("!H", len(query)) + query)
                header = sock.recv(2)
                if len(header) < 2:
                    return transport, "FAIL", "short tcp header"
                (length,) = struct.unpack("!H", header)
                data = b""
                while len(data) < length:
                    chunk = sock.recv(length - len(data))
                    if not chunk:
                        break
                    data += chunk
        else:
            with socket.socket(family, socket.SOCK_DGRAM) as sock:
                sock.settimeout(timeout)
                sock.sendto(query, address)
                data, _addr = sock.recvfrom(4096)
    except (socket.timeout, TimeoutError):
        return transport, "FAIL", "timeout"
    except OSError as exc:
        return transport, "FAIL", f"{type(exc).__name__}: {exc.errno or exc}"
    result, detail = parse_response(data, qid)
    return transport, result, detail


def probe_http(spec, timeout):
    host, sep, port_s = spec.rpartition(":")
    if not sep:
        return "http", "FAIL", "bad --http spec (want HOST:PORT)"
    try:
        port = int(port_s)
    except ValueError:
        return "http", "FAIL", "bad --http spec (want HOST:PORT)"
    try:
        conn = http.client.HTTPSConnection(
            host, port, timeout=timeout,
            context=ssl._create_unverified_context())
        conn.request("HEAD", "/")
        resp = conn.getresponse()
        status = resp.status
        conn.close()
        return "http", ("PASS" if status < 500 else "FAIL"), f"status={status} https"
    except Exception as exc:
        return "http", "FAIL", f"https {type(exc).__name__}"


def resolv_conf_servers():
    servers = []
    try:
        with open("/etc/resolv.conf") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) == 2 and parts[0] == "nameserver":
                    servers.append(parts[1])
    except OSError:
        pass
    return servers


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("servers", nargs="*", help="DNS server hosts to probe")
    parser.add_argument("--label", action="append", default=[],
                        metavar="LABEL=HOST", help="label a server in output")
    parser.add_argument("--name", default="example.com")
    parser.add_argument("--port", type=int, default=53)
    parser.add_argument("--timeout", type=float, default=3.0)
    parser.add_argument("--http", action="append", default=[],
                        metavar="HOST:PORT", help="also HTTP HEAD this admin interface")
    args = parser.parse_args(argv)

    targets = []
    for item in args.label:
        label, sep, host = item.partition("=")
        if not sep or not host:
            parser.error(f"bad --label {item!r} (want LABEL=HOST)")
        targets.append((label, host))
    for spec in args.http:
        host, sep, port_s = spec.rpartition(":")
        if not sep or not host:
            parser.error(f"bad --http {spec!r} (want HOST:PORT)")
        try:
            int(port_s)
        except ValueError:
            parser.error(f"bad --http {spec!r} (want HOST:PORT with numeric port)")
    for host in args.servers:
        targets.append((host, host))
    if not targets:
        targets = [(s, s) for s in resolv_conf_servers()]
    if not targets:
        print("FAIL no DNS servers given and none in /etc/resolv.conf", file=sys.stderr)
        return 2

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    failed = 0
    for label, host in targets:
        for use_tcp in (False, True):
            transport, result, detail = probe_dns(
                host, args.port, args.name, args.timeout, use_tcp)
            if result != "PASS":
                failed += 1
            print(f"{stamp} label={label} host={host} transport={transport} "
                  f"port={args.port} result={result} detail={detail}")
    for spec in args.http:
        transport, result, detail = probe_http(spec, args.timeout)
        if result != "PASS":
            failed += 1
        print(f"{stamp} label={spec} host={spec} transport={transport} "
              f"port=- result={result} detail={detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
