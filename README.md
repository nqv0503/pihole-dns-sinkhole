# 🛡️ DNS Sinkhole cho mạng gia đình (Pi-hole)

Dựng **Pi-hole** làm DNS server nội bộ để **chặn quảng cáo, tracker và tên miền độc hại cho mọi thiết bị trong nhà** (điện thoại, Smart TV, laptop) mà không cần cài gì lên từng máy.

*Network-wide ad and malware blocking using Pi-hole as a local DNS sinkhole, deployed with Docker, plus a hand-written DNS client (raw UDP sockets) to verify blocking.*

> 📌 **Trạng thái:** file cấu hình và hướng dẫn đã sẵn sàng. Ảnh chụp dashboard và số liệu thực tế sẽ được bổ sung sau khi triển khai trên mạng nhà.

## Nguyên lý: DNS sinkhole là gì?
```
                     ┌──────────────┐  tên miền bình thường   ┌────────────────┐
 Điện thoại ──DNS──▶ │   Pi-hole    │ ──────────────────────▶ │ DNS cấp trên   │
  "ads.xyz.com?"     │ 192.168.0.2  │                         │ (1.1.1.1)      │
                     └──────┬───────┘                         └────────────────┘
                            │ tên miền nằm trong blocklist
                            ▼
                   trả về 0.0.0.0  →  quảng cáo không tải được ("rơi vào hố")
```
Mọi thiết bị đều phải hỏi DNS trước khi kết nối tới một tên miền. Pi-hole đứng ở giữa: tên miền nào nằm trong **danh sách chặn** thì trả về địa chỉ vô nghĩa `0.0.0.0`, còn lại thì hỏi tiếp DNS cấp trên như bình thường.

## Sơ đồ triển khai
```
Internet ── Router (192.168.0.1) ─┬─ Pi-hole server (192.168.0.2, IP tĩnh)
            DHCP cấp DNS =        ├─ Laptop
            192.168.0.2           ├─ Điện thoại
                                  └─ Smart TV
```
Router vẫn làm DHCP như cũ, chỉ đổi **DNS server cấp cho thiết bị** thành IP của Pi-hole.

## Cấu trúc repo
| File | Nội dung |
|---|---|
| `docker-compose.yml` | Chạy Pi-hole v6 bằng Docker |
| `.env.example` | Mật khẩu quản trị, DNS cấp trên |
| `config/adlists.txt` | Danh sách chặn bổ sung (có list riêng cho Việt Nam) |
| `scripts/dns_query.py` | DNS client tự viết bằng socket UDP để kiểm tra chặn |
| `docs/setup-guide.md` | Hướng dẫn chi tiết từ cài Ubuntu đến cấu hình router |

## Triển khai nhanh
Cần một máy Linux chạy 24/7 trong LAN: Raspberry Pi, máy tính cũ hoặc máy ảo Ubuntu ở chế độ **Bridged**.
```bash
git clone https://github.com/nqv0503/pihole-dns-sinkhole.git
cd pihole-dns-sinkhole
cp .env.example .env          # sửa mật khẩu trong file .env
docker compose up -d
```
Sau đó:
1. Mở `http://<IP-máy-chủ>/admin` và đăng nhập.
2. Vào **Lists**, thêm các link trong `config/adlists.txt`, rồi chạy **Update Gravity**.
3. Vào trang quản trị router, đổi **DNS trong phần DHCP** thành IP của Pi-hole.
4. Trên các thiết bị, ngắt rồi kết nối lại Wi-Fi để nhận DNS mới.

Chi tiết từng bước, kể cả các lỗi hay gặp, nằm trong [docs/setup-guide.md](docs/setup-guide.md).

## Kiểm tra bằng DNS client tự viết
`scripts/dns_query.py` tự tạo gói DNS theo RFC 1035 (header 12 byte, mã hóa tên miền dạng nhãn, đọc phần Answer có nén con trỏ `0xC0`) và gửi qua UDP cổng 53. Không dùng thư viện ngoài.
```bash
python scripts/dns_query.py 192.168.0.2 example.com doubleclick.net
```
Khi **chưa** có Pi-hole (hỏi thẳng router), kết quả đã chạy thật:
```
Tên miền                    Trạng thái  Thời gian   Kết quả
---------------------------------------------------------------------------
example.com                 NOERROR       83.2 ms    104.20.23.154, 172.66.147.243
doubleclick.net             NOERROR      271.6 ms    74.125.68.139, 74.125.68.100, ...
khong-ton-tai-abcxyz.com    NXDOMAIN     116.4 ms    -
```
Khi **có** Pi-hole, `doubleclick.net` sẽ trả về `0.0.0.0` và script in ra **BỊ CHẶN**.

Có thể đối chiếu bằng công cụ có sẵn:
```bash
nslookup doubleclick.net 192.168.0.2
```

## Kiến thức áp dụng
- **DNS**: phân giải đệ quy, bản ghi A, mã trả về NOERROR/NXDOMAIN, TTL và cache
- **DHCP**: router cấp IP, gateway và DNS server cho thiết bị (DHCP option 6)
- **Docker**: ánh xạ cổng, volume lưu dữ liệu, biến môi trường
- **Linux**: xung đột cổng 53 với `systemd-resolved`, đặt IP tĩnh bằng Netplan
- **Lập trình socket**: đóng gói và phân tích gói tin nhị phân bằng `struct`

## Giới hạn đã biết
- Không chặn được quảng cáo **cùng tên miền với nội dung**, ví dụ quảng cáo YouTube.
- Thiết bị dùng **DNS-over-HTTPS** (Chrome, Firefox bật Secure DNS) sẽ đi vòng qua Pi-hole.
- Pi-hole là **điểm lỗi duy nhất**: máy chủ tắt thì cả nhà mất DNS. Nên đặt DNS phụ là `1.1.1.1` trong giai đoạn thử nghiệm.

## Hướng phát triển
- [ ] Dùng **Unbound** làm DNS đệ quy riêng, không phụ thuộc DNS cấp trên
- [ ] Kết hợp với VPN WireGuard để được lọc quảng cáo cả khi ở ngoài ([wireguard-home-vpn](https://github.com/nqv0503/wireguard-home-vpn))
- [ ] Đưa số liệu truy vấn lên Grafana

## Tác giả
**Nguyễn Quốc Việt** · [GitHub](https://github.com/nqv0503) · Giấy phép [MIT](LICENSE)
