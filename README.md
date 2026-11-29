# 🛡️ DNS Sinkhole cho mạng gia đình (Pi-hole)

Dựng **Pi-hole** làm DNS server nội bộ để **chặn quảng cáo, tracker và tên miền độc hại cho mọi thiết bị trong nhà** (điện thoại, Smart TV, laptop) mà không cần cài gì lên từng máy.

*Network-wide ad and malware blocking with Pi-hole running in Docker on an Ubuntu Server VM (VirtualBox, bridged networking), plus a hand-written DNS client using raw UDP sockets to verify blocking.*

## 📌 Tiến độ
| Hạng mục | Trạng thái |
|---|---|
| Máy ảo Ubuntu Server 26.04.1 LTS trên VirtualBox (Bridged, 2 CPU, 2 GB RAM, 20 GB) | ✅ Xong |
| Truy cập máy chủ từ Windows qua SSH | ✅ Xong |
| DNS client tự viết `scripts/dns_query.py` | ✅ Đã chạy thử |
| Cài Docker, chạy Pi-hole | ⏳ Đang làm |
| Cố định IP máy chủ, trỏ DNS của router về Pi-hole | ⬜ |
| Ảnh chụp dashboard và số liệu chặn thực tế | ⬜ |

## Nguyên lý: DNS sinkhole là gì?
```
                     ┌──────────────┐  tên miền bình thường   ┌────────────────┐
 Điện thoại ──DNS──▶ │   Pi-hole    │ ──────────────────────▶ │ DNS cấp trên   │
  "ads.xyz.com?"     │ 192.168.1.81 │                         │ (1.1.1.1)      │
                     └──────┬───────┘                         └────────────────┘
                            │ tên miền nằm trong blocklist
                            ▼
                   trả về 0.0.0.0  →  quảng cáo không tải được ("rơi vào hố")
```
Mọi thiết bị đều phải hỏi DNS trước khi kết nối tới một tên miền. Pi-hole đứng ở giữa: tên miền nào nằm trong **danh sách chặn** thì trả về địa chỉ vô nghĩa `0.0.0.0`, còn lại thì hỏi tiếp DNS cấp trên như bình thường.

## Kiến trúc triển khai thực tế
```
Internet
   │
Router chính 192.168.1.1  (DHCP cấp DNS = IP của Pi-hole)
   ├── Laptop Windows (VirtualBox)
   │      └── Máy ảo Ubuntu Server "pihole"  ← Bridged: có IP riêng 192.168.1.81
   │             └── Docker → container Pi-hole (cổng 53 DNS, 80 web)
   ├── Điện thoại, Smart TV, camera...
   │
   └── Router phụ (WAN 192.168.1.6) → mạng 192.168.0.x
```
**Vì sao đặt Pi-hole ở mạng router chính?** Mạng nhà có 2 router lồng nhau (double NAT). NAT chỉ cho kết nối đi **từ trong ra**: thiết bị ở mạng phụ `192.168.0.x` vẫn hỏi được Pi-hole ở mạng chính, nhưng chiều ngược lại thì không. Đặt ở mạng chính nên phục vụ được **cả hai mạng**.

**Vì sao dùng Bridged Adapter?** Ở chế độ NAT mặc định, máy ảo nằm sau NAT của VirtualBox (`10.0.2.x`), các thiết bị khác không gửi truy vấn DNS tới được. Bridged cho máy ảo nhận IP thật từ router, như một máy độc lập trong mạng. MAC của nó bắt đầu bằng `08:00:27`, mã OUI của VirtualBox.

## Cấu trúc repo
| File | Nội dung |
|---|---|
| `docker-compose.yml` | Chạy Pi-hole v6 bằng Docker |
| `.env.example` | Mật khẩu web quản trị, DNS cấp trên |
| `config/adlists.txt` | Danh sách chặn bổ sung, có list riêng cho Việt Nam |
| `scripts/dns_query.py` | DNS client tự viết bằng socket UDP để kiểm tra việc chặn |
| `docs/setup-guide.md` | Hướng dẫn chi tiết từ tạo máy ảo đến cấu hình router |

## Triển khai nhanh (trên Ubuntu Server)
```bash
# 1. Cài Docker từ kho của Ubuntu
sudo apt update && sudo apt install -y docker.io docker-compose-v2 git
sudo usermod -aG docker $USER          # đăng xuất rồi SSH lại

# 2. Giải phóng cổng 53 (systemd-resolved đang chiếm)
sudo sed -i 's/#DNSStubListener=yes/DNSStubListener=no/' /etc/systemd/resolved.conf
sudo ln -sf /run/systemd/resolve/resolv.conf /etc/resolv.conf
sudo systemctl restart systemd-resolved

# 3. Chạy Pi-hole
git clone https://github.com/nqv0503/pihole-dns-sinkhole.git
cd pihole-dns-sinkhole
cp .env.example .env && nano .env      # đặt mật khẩu web
docker compose up -d
docker ps                              # chờ trạng thái (healthy)
```
Giao diện quản trị: `http://<IP-máy-chủ>/admin`. Chi tiết từng bước, kể cả tạo máy ảo và cấu hình router, xem [docs/setup-guide.md](docs/setup-guide.md).

## Kiểm tra
**Bằng công cụ có sẵn (từ Windows):**
```
nslookup google.com 192.168.1.81         → IP thật
nslookup doubleclick.net 192.168.1.81    → 0.0.0.0  (bị chặn)
```

**Bằng DNS client tự viết:** `scripts/dns_query.py` tự tạo gói DNS theo RFC 1035 (header 12 byte, mã hóa tên miền dạng nhãn, đọc phần Answer có nén con trỏ `0xC0`) và gửi qua UDP cổng 53, không dùng thư viện ngoài.
```bash
python scripts/dns_query.py 192.168.1.81 example.com doubleclick.net
```
Kết quả chạy thật khi **chưa có** Pi-hole (hỏi thẳng DNS của router):
```
Tên miền                    Trạng thái  Thời gian   Kết quả
---------------------------------------------------------------------------
example.com                 NOERROR       83.2 ms    104.20.23.154, 172.66.147.243
doubleclick.net             NOERROR      271.6 ms    74.125.68.139, 74.125.68.100, ...
khong-ton-tai-abcxyz.com    NXDOMAIN     116.4 ms    -
```
Khi **có** Pi-hole, `doubleclick.net` trả về `0.0.0.0` và script in ra **BỊ CHẶN**.

## Ghi chép trong quá trình làm
- **VirtualBox không nhận ra ISO Ubuntu 26.04** (bản mới hơn VirtualBox), nên phải chọn tay hệ điều hành `Linux / Ubuntu (64-bit)`.
- **Lỗi `VERR_NOT_SUPPORTED` khi gắn ISO:** file mới tải được 188 MB trên khoảng 2,7 GB. Tải lại bằng trình duyệt có trình quản lý tải là xong.
- **IP máy chủ đổi từ `.80` sang `.81` sau lần khởi động đầu**, do router cấp IP động qua DHCP. Với một DNS server thì phải **cố định IP** trước khi trỏ router về nó.
- **Linux phân biệt chữ hoa, chữ thường:** đăng nhập bằng `Viet` bị từ chối, phải là `viet`.
- **Fingerprint SSH:** lần SSH đầu tiên, đối chiếu fingerprint ED25519 hiện trên Windows với dòng cloud-init in ra lúc máy chủ khởi động lần đầu, để chắc chắn đang kết nối đúng máy.

## Kiến thức áp dụng
- **DNS:** phân giải đệ quy, bản ghi A, mã trả về NOERROR/NXDOMAIN, TTL và cache
- **DHCP:** router cấp IP, gateway và DNS server cho thiết bị (DHCP option 6), DHCP reservation
- **Ảo hóa:** VirtualBox, chế độ mạng NAT và Bridged
- **Linux:** SSH, `apt`, `sudo`, nhóm người dùng, xung đột cổng 53 với `systemd-resolved`, Netplan
- **Docker:** container, ánh xạ cổng, volume lưu dữ liệu, biến môi trường
- **Lập trình socket:** đóng gói và phân tích gói tin nhị phân bằng `struct`

## Giới hạn đã biết
- Không chặn được quảng cáo **cùng tên miền với nội dung**, ví dụ quảng cáo YouTube.
- Thiết bị dùng **DNS-over-HTTPS** (Chrome, Firefox bật Secure DNS) sẽ đi vòng qua Pi-hole.
- Pi-hole chạy trên máy ảo trong laptop: **laptop tắt là cả nhà mất DNS**. Giai đoạn thử nghiệm nên chỉ trỏ vài thiết bị; dùng lâu dài thì chuyển sang Raspberry Pi (cấu hình Docker giữ nguyên).

## Hướng phát triển
- [ ] Cố định IP máy chủ và trỏ DNS của router về Pi-hole
- [ ] Chụp dashboard, ghi lại tỉ lệ truy vấn bị chặn sau 24 giờ
- [ ] Dùng **Unbound** làm DNS đệ quy riêng, không phụ thuộc DNS cấp trên
- [ ] Kết hợp với VPN WireGuard để được lọc quảng cáo cả khi ở ngoài ([wireguard-home-vpn](https://github.com/nqv0503/wireguard-home-vpn))
- [ ] Chuyển sang Raspberry Pi để chạy 24/7

## Tác giả
**Nguyễn Quốc Việt** — Sinh viên Kỹ thuật Điện tử - Viễn thông, ĐH Khoa học Tự nhiên, ĐHQG-HCM · [GitHub](https://github.com/nqv0503) · Giấy phép [MIT](LICENSE)
