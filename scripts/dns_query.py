"""
dns_query.py - Tự gửi truy vấn DNS bằng socket UDP (không dùng thư viện ngoài)
==============================================================================
Mục đích: kiểm tra Pi-hole có chặn tên miền quảng cáo hay không, đồng thời
hiểu cấu trúc gói tin DNS (RFC 1035) ở mức byte.

Cách dùng:
    python dns_query.py <dns_server> <ten_mien> [<ten_mien> ...]
    python dns_query.py 192.168.0.2 example.com doubleclick.net

Kết quả mong đợi khi Pi-hole hoạt động:
    example.com      -> IP thật          (cho qua)
    doubleclick.net  -> 0.0.0.0          (bị chặn = "sinkhole")
"""

import random
import socket
import struct
import sys
import time

QTYPE_A = 1
QCLASS_IN = 1
RCODES = {0: "NOERROR", 1: "FORMERR", 2: "SERVFAIL", 3: "NXDOMAIN", 4: "NOTIMP", 5: "REFUSED"}


def build_query(domain: str) -> tuple[int, bytes]:
    """Tạo gói DNS query loại A.

    Header 12 byte: ID | Flags | QDCOUNT | ANCOUNT | NSCOUNT | ARCOUNT
    Flags 0x0100 = bật bit RD (Recursion Desired): nhờ server tự đi hỏi giùm.
    """
    query_id = random.randint(0, 0xFFFF)
    header = struct.pack("!HHHHHH", query_id, 0x0100, 1, 0, 0, 0)
    # Tên miền mã hóa thành các nhãn: 7"example"3"com"0
    qname = b"".join(bytes([len(p)]) + p.encode() for p in domain.strip(".").split(".")) + b"\x00"
    question = qname + struct.pack("!HH", QTYPE_A, QCLASS_IN)
    return query_id, header + question


def skip_name(data: bytes, offset: int) -> int:
    """Bỏ qua một tên miền trong gói trả lời (có thể bị nén bằng con trỏ 0xC0)."""
    while True:
        length = data[offset]
        if length == 0:
            return offset + 1
        if length & 0xC0 == 0xC0:  # con trỏ nén: 2 byte
            return offset + 2
        offset += 1 + length


def parse_response(data: bytes, expected_id: int) -> tuple[str, list[str]]:
    resp_id, flags, qdcount, ancount, _, _ = struct.unpack("!HHHHHH", data[:12])
    if resp_id != expected_id:
        raise ValueError("ID trả lời không khớp với ID truy vấn")
    rcode = RCODES.get(flags & 0x000F, str(flags & 0x000F))

    offset = 12
    for _ in range(qdcount):  # bỏ qua phần Question
        offset = skip_name(data, offset) + 4

    ips = []
    for _ in range(ancount):  # đọc phần Answer
        offset = skip_name(data, offset)
        rtype, _rclass, _ttl, rdlength = struct.unpack("!HHIH", data[offset:offset + 10])
        offset += 10
        if rtype == QTYPE_A and rdlength == 4:
            ips.append(socket.inet_ntoa(data[offset:offset + 4]))
        offset += rdlength
    return rcode, ips


def query(server: str, domain: str, timeout: float = 3.0) -> tuple[str, list[str], float]:
    query_id, packet = build_query(domain)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(timeout)
        start = time.perf_counter()
        s.sendto(packet, (server, 53))
        data, _ = s.recvfrom(512)
        elapsed_ms = (time.perf_counter() - start) * 1000
    rcode, ips = parse_response(data, query_id)
    return rcode, ips, elapsed_ms


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    server, domains = sys.argv[1], sys.argv[2:]
    print(f"DNS server: {server}\n")
    print(f"{'Tên miền':<28}{'Trạng thái':<12}{'Thời gian':<12}Kết quả")
    print("-" * 75)
    for domain in domains:
        try:
            rcode, ips, ms = query(server, domain)
        except socket.timeout:
            print(f"{domain:<28}{'TIMEOUT':<12}")
            continue
        blocked = ips and all(ip == "0.0.0.0" for ip in ips)
        verdict = "BỊ CHẶN" if blocked else ", ".join(ips) or "-"
        print(f"{domain:<28}{rcode:<12}{ms:>6.1f} ms    {verdict}")


if __name__ == "__main__":
    main()
