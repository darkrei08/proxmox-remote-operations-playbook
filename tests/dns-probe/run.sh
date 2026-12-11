#!/bin/sh
# Offline tests for scripts/proxmox/dns-resolver-probe.py: a local UDP/TCP DNS
# responder answers, a closed port fails, and exit codes follow the contract.
# Run: sh tests/dns-probe/run.sh
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
SCRIPT=$ROOT/scripts/proxmox/dns-resolver-probe.py
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
pass=0
failed=0
ok() { printf 'PASS %s\n' "$1"; pass=$((pass+1)); }
fail() { printf 'FAIL %s: %s\n' "$1" "$2"; failed=$((failed+1)); }

cat > "$TMP/responder.py" <<'EOF'
import socket, struct, threading, sys
port = int(sys.argv[1])
bind = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
family = socket.AF_INET6 if ":" in bind else socket.AF_INET
addr = (bind, port, 0, 0) if family == socket.AF_INET6 else (bind, port)
def handle(data, tcp):
    qid = struct.unpack("!H", data[:2])[0]
    answer = data[:12] + b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 300, 4) + socket.inet_aton("93.184.216.34")
    hdr = struct.pack("!HHHHHH", qid, 0x8180, 1, 1, 0, 0)
    return hdr + data[12:] + answer[12:]
udp = socket.socket(family, socket.SOCK_DGRAM)
udp.bind(addr)
tcpd = socket.socket(family, socket.SOCK_STREAM)
tcpd.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
tcpd.bind(addr); tcpd.listen(5)
def serve_tcp():
    while True:
        conn, _ = tcpd.accept()
        hdr = conn.recv(2)
        (n,) = struct.unpack("!H", hdr)
        data = b""
        while len(data) < n:
            data += conn.recv(n - len(data))
        resp = handle(data, True)
        conn.sendall(struct.pack("!H", len(resp)) + resp)
        conn.close()
threading.Thread(target=serve_tcp, daemon=True).start()
while True:
    data, addr = udp.recvfrom(4096)
    udp.sendto(handle(data, False), addr)
EOF

python3 "$TMP/responder.py" 15353 &
RESP_PID=$!
sleep 1

python3 "$TMP/responder.py" 15355 ::1 &
RESP6_PID=$!
sleep 1

out=$(python3 "$SCRIPT" --port 15353 --timeout 2 127.0.0.1 2>&1); rc=$?
if [ $rc -eq 0 ]; then ok "answering server exits 0"; else fail "answering server exits 0" "rc=$rc out=$out"; fi
printf '%s\n' "$out" | grep -q 'transport=udp.*result=PASS' && ok "udp PASS line" || fail "udp PASS line" "$out"
printf '%s\n' "$out" | grep -q 'transport=tcp.*result=PASS' && ok "tcp PASS line" || fail "tcp PASS line" "$out"

out=$(python3 "$SCRIPT" --port 15354 --timeout 1 127.0.0.1 2>&1); rc=$?
if [ $rc -eq 1 ]; then ok "closed port exits 1"; else fail "closed port exits 1" "rc=$rc out=$out"; fi
printf '%s\n' "$out" | grep -q 'result=FAIL' && ok "closed port FAIL line" || fail "closed port FAIL line" "$out"

out=$(python3 "$SCRIPT" --label bad 2>&1); rc=$?
if [ $rc -eq 2 ]; then ok "bad label exits 2"; else fail "bad label exits 2" "rc=$rc out=$out"; fi

out=$(python3 "$SCRIPT" --http host:abc 127.0.0.1 2>&1); rc=$?
if [ $rc -eq 2 ]; then ok "bad http port exits 2"; else fail "bad http port exits 2" "rc=$rc out=$out"; fi
printf '%s\n' "$out" | grep -q 'Traceback' && fail "bad http port no traceback" "$out" || ok "bad http port no traceback"

out=$(python3 "$SCRIPT" --port 15355 --timeout 2 ::1 2>&1); rc=$?
if [ $rc -eq 0 ]; then ok "ipv6 answering server exits 0"; else fail "ipv6 answering server exits 0" "rc=$rc out=$out"; fi
printf '%s\n' "$out" | grep -q 'transport=udp.*result=PASS' && ok "ipv6 udp PASS line" || fail "ipv6 udp PASS line" "$out"
printf '%s\n' "$out" | grep -q 'transport=tcp.*result=PASS' && ok "ipv6 tcp PASS line" || fail "ipv6 tcp PASS line" "$out"

kill $RESP_PID $RESP6_PID 2>/dev/null
printf '%s passed, %s failed\n' "$pass" "$failed"
[ "$failed" -eq 0 ]
