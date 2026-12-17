from datetime import datetime, timedelta
from decimal import Decimal
from werkzeug.security import generate_password_hash
from models import (
    ChiTietDonHang,
    ChiTietPhieuNhap,
    DanhMuc,
    DonHang,
    GioHang,
    PhieuNhap,
    SanPham,
    TaiKhoan,
    db,
)


def seed_data(reset: bool = False) -> None:
    """Khởi tạo 8 bảng SQLite và nạp dữ liệu mẫu linh kiện IoT."""
    if reset:
        db.drop_all()
    db.create_all()

    if TaiKhoan.query.first() is not None:
        print("[i] Cơ sở dữ liệu đã có dữ liệu. Bỏ qua nạp mẫu (dùng seed.py --reset để tạo mới lại).")
        return

    # 1. Tạo tài khoản Admin & Khách hàng mẫu
    admin = TaiKhoan(
        ho_ten="Lâm Minh Nam",
        email="nam@gmail.com",
        mat_khau_bam=generate_password_hash("123456"),
        sdt="0901234567",
        dia_chi="Số 1 Đại Cồ Việt, Hai Bà Trưng, Hà Nội",
        vai_tro="Admin",
        trang_thai=True,
    )
    khach = TaiKhoan(
        ho_ten="Trần Minh Khoa",
        email="khach@gmail.com",
        mat_khau_bam=generate_password_hash("123456"),
        sdt="0912345678",
        dia_chi="144 Xuân Thủy, Cầu Giấy, Hà Nội",
        vai_tro="KhachHang",
        trang_thai=True,
    )
    db.session.add_all([admin, khach])
    db.session.flush()

    # 2. Tạo danh mục linh kiện IoT
    dm_vdk = DanhMuc(
        ten_danh_muc="Bo mạch & Vi điều khiển",
        mo_ta="Arduino, ESP32, Raspberry Pi Pico và các kit phát triển nhúng",
    )
    dm_cb = DanhMuc(
        ten_danh_muc="Cảm biến IoT",
        mo_ta="Cảm biến nhiệt độ, độ ẩm, khoảng cách, khí gas, ánh sáng",
    )
    dm_md = DanhMuc(
        ten_danh_muc="Module Đóng cắt & Truyền thông",
        mo_ta="Module Relay, LoRa, RF, WiFi, nguồn và điều khiển tải",
    )
    db.session.add_all([dm_vdk, dm_cb, dm_md])
    db.session.flush()

    # 3. Tạo 8 sản phẩm mẫu (khớp bộ ảnh có sẵn trong static/images/products)
    ds_sp = [
        SanPham(
            ma_danh_muc=dm_vdk.ma_danh_muc,
            ten_san_pham="Arduino Uno R3 DIP (Kèm cáp USB)",
            mo_ta="Bo mạch vi điều khiển ATmega328P chuẩn DIP dễ thay thế, điện áp 5V, 14 chân Digital I/O và 6 chân Analog Input, phù hợp học tập và làm đồ án IoT.",
            hinh_anh="arduino.jpg",
            gia_ban=Decimal("165000"),
            don_vi_tinh="Bo",
            so_luong_ton=25,
            trang_thai=True,
        ),
        SanPham(
            ma_danh_muc=dm_vdk.ma_danh_muc,
            ten_san_pham="ESP32 DevKit V1 WiFi + Bluetooth Dual Core",
            mo_ta="Kit phát triển ESP-WROOM-32 tích hợp WiFi 2.4GHz và Bluetooth BLE, chip nạp CP2102 ổn định, 30 chân GPIO cho các hệ thống nhà thông minh.",
            hinh_anh="esp32.jpg",
            gia_ban=Decimal("125000"),
            don_vi_tinh="Bo",
            so_luong_ton=30,
            trang_thai=True,
        ),
        SanPham(
            ma_danh_muc=dm_vdk.ma_danh_muc,
            ten_san_pham="Raspberry Pi Pico RP2040 Dual-Core ARM",
            mo_ta="Bo mạch vi điều khiển RP2040 xung nhịp 133MHz, 264KB SRAM, 2MB Flash, hỗ trợ lập trình MicroPython và C/C++.",
            hinh_anh="pico.jpg",
            gia_ban=Decimal("115000"),
            don_vi_tinh="Bo",
            so_luong_ton=8,  # Tồn thấp (1-10) để hiển thị cảnh báo trên Dashboard
            trang_thai=True,
        ),
        SanPham(
            ma_danh_muc=dm_cb.ma_danh_muc,
            ten_san_pham="Cảm biến nhiệt độ và độ ẩm DHT11 Module",
            mo_ta="Module DHT11 kèm điện trở kéo lên sẵn, giao tiếp 1-Wire đơn giản, dải đo nhiệt độ 0-50°C và độ ẩm 20-90% RH.",
            hinh_anh="dht11.jpg",
            gia_ban=Decimal("28000"),
            don_vi_tinh="Module",
            so_luong_ton=45,
            trang_thai=True,
        ),
        SanPham(
            ma_danh_muc=dm_cb.ma_danh_muc,
            ten_san_pham="Cảm biến siêu âm đo khoảng cách HC-SR04",
            mo_ta="Đo khoảng cách từ 2cm đến 400cm với sai số ~3mm, dùng cho robot tránh vật cản, đo mực nước bể chứa tự động.",
            hinh_anh="hc.jpg",
            gia_ban=Decimal("25000"),
            don_vi_tinh="Cái",
            so_luong_ton=10,  # Tồn = 10 để kiểm thử đặt 2 sản phẩm còn 8 theo kịch bản
            trang_thai=True,
        ),
        SanPham(
            ma_danh_muc=dm_cb.ma_danh_muc,
            ten_san_pham="Cảm biến khí Gas và Khói MQ-2",
            mo_ta="Phát hiện khí LPG, Propane, Metan và khói cháy, có cả ngõ ra Analog (AO) và Digital (DO) chỉnh ngưỡng bằng biến trở.",
            hinh_anh="mq2.jpg",
            gia_ban=Decimal("35000"),
            don_vi_tinh="Module",
            so_luong_ton=5,  # Sắp hết hàng
            trang_thai=True,
        ),
        SanPham(
            ma_danh_muc=dm_md.ma_danh_muc,
            ten_san_pham="Module Relay 1 Kênh 5V Cách ly Opto",
            mo_ta="Đóng ngắt tải AC 250V/10A hoặc DC 30V/10A, có jumper chọn kích mức cao (High) hoặc mức thấp (Low) an toàn cho vi điều khiển.",
            hinh_anh="relay.jpg",
            gia_ban=Decimal("22000"),
            don_vi_tinh="Module",
            so_luong_ton=40,
            trang_thai=True,
        ),
        SanPham(
            ma_danh_muc=dm_md.ma_danh_muc,
            ten_san_pham="Module thu phát không dây LoRa SX1278 433MHz",
            mo_ta="Truyền thông tầm xa tiết kiệm năng lượng lên đến vài km ngoài trời, giao tiếp SPI, tặng kèm anten lò xo 433MHz.",
            hinh_anh="lora.jpg",
            gia_ban=Decimal("95000"),
            don_vi_tinh="Module",
            so_luong_ton=0,  # Hết hàng (0) để kiểm thử cảnh báo hết hàng
            trang_thai=True,
        ),
    ]
    db.session.add_all(ds_sp)
    db.session.flush()

    # 4. Tạo 1 Phiếu nhập kho mẫu ban đầu (tích hợp thông tin NCC)
    pn_mau = PhieuNhap(
        ten_nha_cung_cap="Công ty TNHH Linh kiện Điện tử Hshop",
        sdt_nha_cung_cap="02866704455",
        dia_chi_ncc="269/20 Lý Thường Kiệt, Quận 11, TP.HCM",
        ma_tai_khoan=admin.ma_tai_khoan,
        ngay_nhap=datetime.now() - timedelta(days=5),
        ghi_chu="Nhập lô hàng linh kiện IoT đầu kỳ phục vụ học kỳ mới",
    )
    db.session.add(pn_mau)
    db.session.flush()

    ct_nhaps = [
        (ds_sp[0], 26, Decimal("120000")),
        (ds_sp[1], 32, Decimal("90000")),
        (ds_sp[2], 8, Decimal("82000")),
        (ds_sp[3], 47, Decimal("16000")),
        (ds_sp[4], 10, Decimal("14000")),
        (ds_sp[5], 5, Decimal("21000")),
        (ds_sp[6], 41, Decimal("12000")),
    ]
    tong_nhap = Decimal("0")
    for sp, sl_nhap, gia_nhap in ct_nhaps:
        tt = gia_nhap * sl_nhap
        tong_nhap += tt
        db.session.add(
            ChiTietPhieuNhap(
                ma_phieu_nhap=pn_mau.ma_phieu_nhap,
                ma_san_pham=sp.ma_san_pham,
                so_luong_nhap=sl_nhap,
                don_gia_nhap=gia_nhap,
                thanh_tien=tt,
            )
        )
    pn_mau.tong_tien = tong_nhap

    # 5. Tạo 2 Đơn hàng mẫu (1 đơn Đã giao có xuất kho, 1 đơn Chờ xác nhận)
    don_da_giao = DonHang(
        ma_tai_khoan=khach.ma_tai_khoan,
        nguoi_xuat_id=admin.ma_tai_khoan,
        ngay_dat=datetime.now() - timedelta(days=2),
        ngay_xuat=datetime.now() - timedelta(days=1),
        nguoi_nhan=khach.ho_ten,
        sdt_nguoi_nhan=khach.sdt,
        dia_chi_giao=khach.dia_chi,
        phuong_thuc_tt="COD",
        trang_thai="DaGiao",
        ghi_chu="Giao giờ hành chính tại cổng trường",
        tong_tien=Decimal("306000"),
    )
    db.session.add(don_da_giao)
    db.session.flush()
    db.session.add_all(
        [
            ChiTietDonHang(
                ma_don_hang=don_da_giao.ma_don_hang,
                ma_san_pham=ds_sp[1].ma_san_pham,  # ESP32 x2
                so_luong=2,
                don_gia=Decimal("125000"),
                thanh_tien=Decimal("250000"),
            ),
            ChiTietDonHang(
                ma_don_hang=don_da_giao.ma_don_hang,
                ma_san_pham=ds_sp[3].ma_san_pham,  # DHT11 x2
                so_luong=2,
                don_gia=Decimal("28000"),
                thanh_tien=Decimal("56000"),
            ),
        ]
    )

    don_cho = DonHang(
        ma_tai_khoan=khach.ma_tai_khoan,
        ngay_dat=datetime.now() - timedelta(hours=3),
        nguoi_nhan=khach.ho_ten,
        sdt_nguoi_nhan=khach.sdt,
        dia_chi_giao=khach.dia_chi,
        phuong_thuc_tt="COD",
        trang_thai="ChoXacNhan",
        ghi_chu="Kiểm tra kỹ cáp USB giúp mình",
        tong_tien=Decimal("187000"),
    )
    db.session.add(don_cho)
    db.session.flush()
    db.session.add_all(
        [
            ChiTietDonHang(
                ma_don_hang=don_cho.ma_don_hang,
                ma_san_pham=ds_sp[0].ma_san_pham,  # Arduino x1
                so_luong=1,
                don_gia=Decimal("165000"),
                thanh_tien=Decimal("165000"),
            ),
            ChiTietDonHang(
                ma_don_hang=don_cho.ma_don_hang,
                ma_san_pham=ds_sp[6].ma_san_pham,  # Relay x1
                so_luong=1,
                don_gia=Decimal("22000"),
                thanh_tien=Decimal("22000"),
            ),
        ]
    )

    # 6. Tạo sẵn 1 dòng Giỏ hàng mẫu cho khách
    db.session.add(
        GioHang(
            ma_tai_khoan=khach.ma_tai_khoan,
            ma_san_pham=ds_sp[4].ma_san_pham,  # HC-SR04 (tồn đang = 10)
            so_luong=2,
        )
    )

    db.session.commit()
    print("[+] Đã khởi tạo thành công CSDL SQL Server (IoTShopDB - 8 bảng) và dữ liệu mẫu IoTShop!")
    print("    - Tài khoản Admin : nam@gmail.com   | Mật khẩu: 123456")
    print("    - Tài khoản Khách : khach@gmail.com | Mật khẩu: 123456")


if __name__ == "__main__":
    import sys
    from app import app

    reset_flag = "--reset" in sys.argv
    with app.app_context():
        seed_data(reset=reset_flag)
