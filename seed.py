from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy import inspect, text
from werkzeug.security import generate_password_hash
from models import (
    ChiTietDonHang,
    ChiTietPhieuNhap,
    DanhGia,
    DanhMuc,
    DonHang,
    GioHang,
    MaGiamGia,
    PhieuNhap,
    SanPham,
    TaiKhoan,
    db,
)


def ensure_schema_extensions() -> None:
    """Tự động bổ sung cột/bảng mở rộng (Voucher & Đánh giá sao) an toàn trên cả SQL Server và Cloud DB."""
    db.create_all()

    inspector = inspect(db.engine)
    if inspector.has_table("don_hang"):
        existing_cols = {c["name"].lower() for c in inspector.get_columns("don_hang")}
        dialect = db.engine.dialect.name
        if "ma_voucher" not in existing_cols:
            col_type = "NVARCHAR(30)" if dialect == "mssql" else "VARCHAR(30)"
            db.session.execute(text(f"ALTER TABLE don_hang ADD ma_voucher {col_type} NULL"))
            db.session.commit()
        if "so_tien_giam" not in existing_cols:
            db.session.execute(text("ALTER TABLE don_hang ADD so_tien_giam DECIMAL(18, 2) NOT NULL DEFAULT 0"))
            db.session.commit()

    # Nạp sẵn Voucher ưu đãi mẫu nếu bảng ma_giam_gia đang trống
    if MaGiamGia.query.first() is None:
        db.session.add_all(
            [
                MaGiamGia(
                    ma_code="IOTSV10",
                    mo_ta="Ưu đãi sinh viên giảm 10% (tối đa 50.000đ) cho đơn từ 100.000đ",
                    loai_giam="PHAN_TRAM",
                    gia_tri=Decimal("10"),
                    don_toi_thieu=Decimal("100000"),
                    giam_toi_da=Decimal("50000"),
                    so_luong_con=100,
                    han_su_dung=datetime.now() + timedelta(days=180),
                    trang_thai=True,
                ),
                MaGiamGia(
                    ma_code="IOT20K",
                    mo_ta="Giảm trực tiếp 20.000đ cho đơn linh kiện từ 150.000đ",
                    loai_giam="TIEN_MAT",
                    gia_tri=Decimal("20000"),
                    don_toi_thieu=Decimal("150000"),
                    so_luong_con=50,
                    han_su_dung=datetime.now() + timedelta(days=180),
                    trang_thai=True,
                ),
                MaGiamGia(
                    ma_code="PRO50K",
                    mo_ta="Giảm 50.000đ cho đơn combo đồ án từ 350.000đ",
                    loai_giam="TIEN_MAT",
                    gia_tri=Decimal("50000"),
                    don_toi_thieu=Decimal("350000"),
                    so_luong_con=30,
                    han_su_dung=datetime.now() + timedelta(days=180),
                    trang_thai=True,
                ),
            ]
        )
        db.session.commit()

    # Nạp sẵn Đánh giá kỹ thuật mẫu nếu bảng danh_gia đang trống và đã có sản phẩm/khách
    if DanhGia.query.first() is None:
        khach_tk = TaiKhoan.query.filter_by(vai_tro="KhachHang").first() or TaiKhoan.query.first()
        sp_esp = SanPham.query.filter(SanPham.ten_san_pham.ilike("%ESP32%")).first()
        sp_uno = SanPham.query.filter(SanPham.ten_san_pham.ilike("%Arduino%")).first()
        sp_dht = SanPham.query.filter(SanPham.ten_san_pham.ilike("%DHT11%")).first()
        if khach_tk:
            reviews = []
            if sp_esp:
                reviews.append(
                    DanhGia(
                        ma_san_pham=sp_esp.ma_san_pham,
                        ma_tai_khoan=khach_tk.ma_tai_khoan,
                        so_sao=5,
                        noi_dung="Bo ESP32 chân cắm chắc chắn, chip nạp CP2102 cắm máy tính nhận cổng COM ngay, bắt sóng WiFi làm đồ án Smart Home rất ổn định.",
                        phan_hoi_admin="Cảm ơn bạn đã tin tưởng IoTShop! Cần sơ đồ chân GPIO hoặc code mẫu WebServer bạn cứ nhắn Zalo 0962.515.431 nhé.",
                        da_mua_hang=True,
                        ngay_tao=datetime.now() - timedelta(days=1),
                    )
                )
            if sp_uno:
                reviews.append(
                    DanhGia(
                        ma_san_pham=sp_uno.ma_san_pham,
                        ma_tai_khoan=khach_tk.ma_tai_khoan,
                        so_sao=5,
                        noi_dung="Arduino Uno R3 bản chip cắm DIP kèm sẵn cáp USB rất tiện, nạp code blink test chân Digital chạy mượt 100%.",
                        da_mua_hang=True,
                        ngay_tao=datetime.now() - timedelta(hours=14),
                    )
                )
            if sp_dht:
                reviews.append(
                    DanhGia(
                        ma_san_pham=sp_dht.ma_san_pham,
                        ma_tai_khoan=khach_tk.ma_tai_khoan,
                        so_sao=5,
                        noi_dung="Module DHT11 có sẵn trở kéo lên trên mạch, chỉ cần nối 3 dây VCC, GND, DATA vào ESP32 là đọc được nhiệt độ và độ ẩm chuẩn.",
                        da_mua_hang=True,
                        ngay_tao=datetime.now() - timedelta(hours=8),
                    )
                )
            if reviews:
                db.session.add_all(reviews)
                db.session.commit()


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
    ensure_schema_extensions()
    print("[+] Đã khởi tạo thành công CSDL IoTShop và dữ liệu mẫu!")


if __name__ == "__main__":
    import sys
    from app import app

    reset_flag = "--reset" in sys.argv
    with app.app_context():
        seed_data(reset=reset_flag)
