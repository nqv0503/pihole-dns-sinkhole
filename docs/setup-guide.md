# Hướng dẫn triển khai chi tiết

## 1. Chuẩn bị máy chủ
Chọn một trong các phương án:

| Phương án | Ưu điểm | Lưu ý |
|---|---|---|
| Raspberry Pi | Tiết kiệm điện, chạy 24/7 | Tốn khoảng 1–1,5 triệu đồng |
| Máy tính cũ cài Ubuntu Server | Miễn phí nếu có sẵn máy | Tốn điện hơn |
| Máy ảo VirtualBox/VMware | Thử nghiệm nhanh trên laptop | Card mạng phải để **Bridged Adapter**, không dùng NAT. Laptop tắt thì mất DNS |

⚠️ **Không nên dùng WSL**: WSL mặc định nằm sau NAT của Windows nên các thiết bị khác trong LAN không gửi truy vấn tới được.

### Tạo máy ảo bằng VirtualBox (cách đã dùng trong dự án)
1. Tải **VirtualBox** (gói *Windows hosts*) và **Ubuntu Server LTS** (file `.iso`, khoảng 2,7 GB). Kiểm tra dung lượng file ISO sau khi tải: file thiếu sẽ gây lỗi `VERR_NOT_SUPPORTED` khi gắn vào máy ảo.
2. **New** → đặt tên `pihole`, chọn file ISO. Nếu VirtualBox không tự nhận ra, chọn tay **OS: Linux / Ubuntu (64-bit)** và **bỏ tích** *Unattended Installation*.
3. Cấu hình: **2048 MB RAM, 2 CPU, ổ đĩa 20 GB**.
4. **Settings → Network → Adapter 1 → Bridged Adapter**, chọn card Wi-Fi hoặc Ethernet của máy thật.
5. **Start** → cài Ubuntu Server. Ở màn hình *Network*, ghi lại IP nhận được. Ở màn hình *SSH*, tích **Install OpenSSH server**.
6. Sau khi cài xong, từ Windows: `ssh <username>@<IP-máy-ảo>`.

⚠️ Với Bridged, máy ảo nằm ở mạng mà máy thật đang kết nối. Nếu laptop đổi sang Wi-Fi khác, máy ảo cũng đổi IP theo.

## 2. Đặt IP tĩnh cho máy chủ
DNS server phải có địa chỉ cố định. Có 2 cách:
- **Cách 1 (khuyên dùng):** trong router, mục **DHCP Reservation / Address Reservation**, gán cố định một IP (ví dụ `192.168.0.2`) cho MAC của máy chủ.
- **Cách 2:** đặt IP tĩnh trên Ubuntu bằng Netplan, file `/etc/netplan/01-netcfg.yaml`:
```yaml
network:
  version: 2
  ethernets:
    enp0s3:                     # đổi theo tên card, xem bằng lệnh: ip a
      addresses: [192.168.0.2/24]
      routes:
        - to: default
          via: 192.168.0.1
      nameservers:
        addresses: [1.1.1.1]
```
Sau đó chạy `sudo netplan apply`.

## 3. Cài Docker
Dùng gói có sẵn trong kho của Ubuntu (ổn định, hỗ trợ cả bản Ubuntu mới nhất):
```bash
sudo apt update && sudo apt install -y docker.io docker-compose-v2 git
sudo usermod -aG docker $USER     # đăng xuất rồi SSH lại để có hiệu lực
docker --version && docker compose version
```

## 4. Giải phóng cổng 53 trên Ubuntu
Ubuntu có sẵn `systemd-resolved` chiếm cổng 53, nên Pi-hole sẽ báo lỗi `address already in use`. Kiểm tra:
```bash
sudo ss -lunp | grep :53
```
Tắt phần stub listener:
```bash
sudo sed -i 's/#DNSStubListener=yes/DNSStubListener=no/' /etc/systemd/resolved.conf
sudo ln -sf /run/systemd/resolve/resolv.conf /etc/resolv.conf
sudo systemctl restart systemd-resolved
```

## 5. Chạy Pi-hole
```bash
cp .env.example .env
nano .env                       # đổi PIHOLE_PASSWORD
docker compose up -d
docker logs -f pihole           # xem log, Ctrl+C để thoát
```
Mở trình duyệt vào `http://192.168.0.2/admin`.

## 6. Thêm danh sách chặn
Vào **Lists → Add a new list**, dán từng link trong `config/adlists.txt`, sau đó vào **Tools → Update Gravity**.

## 7. Cấu hình router
Đăng nhập trang quản trị router (thường là `192.168.0.1` hoặc `192.168.1.1`, mật khẩu in trên tem dưới đáy router).

Tìm mục **LAN → DHCP Server**, đổi:
- **Primary DNS:** `192.168.0.2` (IP Pi-hole)
- **Secondary DNS:** để trống. Nếu điền `8.8.8.8`, thiết bị có thể hỏi thẳng Google và bỏ qua Pi-hole.

**Mạng có 2 router lồng nhau (double NAT):** chỉ cần cấu hình DNS trên **router mà các thiết bị đang kết nối trực tiếp**. Pi-hole phải nằm cùng subnet với các thiết bị đó, hoặc router phải định tuyến tới được Pi-hole.

## 8. Kiểm tra
Trên một thiết bị bất kỳ, kết nối lại Wi-Fi, rồi chạy:
```powershell
ipconfig /all          # dòng "DNS Servers" phải là 192.168.0.2
nslookup doubleclick.net
```
Kết quả đúng là `Address: 0.0.0.0`. Hoặc dùng script trong repo:
```bash
python scripts/dns_query.py 192.168.0.2 example.com doubleclick.net
```
Cuối cùng, mở dashboard xem số truy vấn và tỉ lệ bị chặn.

## Xử lý sự cố
| Hiện tượng | Nguyên nhân thường gặp |
|---|---|
| `address already in use` khi chạy Docker | Cổng 53 bị `systemd-resolved` chiếm, xem bước 4 |
| Dashboard không có truy vấn nào | Thiết bị chưa nhận DNS mới. Kết nối lại Wi-Fi, hoặc kiểm tra router còn đặt Secondary DNS |
| Một trang web hợp lệ bị lỗi | Tên miền bị chặn nhầm. Tìm trong **Query Log** rồi bấm **Allow** |
| Chrome vẫn hiện quảng cáo | Chrome đang bật **Secure DNS (DoH)**. Tắt trong Settings → Privacy → Security |
