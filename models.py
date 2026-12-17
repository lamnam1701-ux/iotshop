from datetime import datetime
from decimal import Decimal
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint, UniqueConstraint

db = SQLAlchemy()


# 1. Thực thể Tài khoản
class TaiKhoan(db.Model):
    __tablename__ = "tai_khoan"

    ma_tai_khoan = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ho_ten = db.Column(db.Unicode(100), nullable=False)
    email = db.Column(db.Unicode(120), unique=True, nullable=False)
    mat_khau_bam = db.Column(db.Unicode(255), nullable=False)
    sdt = db.Column(db.Unicode(15))
    dia_chi = db.Column(db.Unicode(255))
    vai_tro = db.Column(db.Unicode(20), nullable=False, default="KhachHang")
    trang_thai = db.Column(db.Boolean, nullable=False, default=True)
    ngay_tao = db.Column(db.DateTime, nullable=False, default=datetime.now)

    __table_args__ = (
        CheckConstraint("vai_tro IN ('KhachHang', 'Admin')", name="ck_taikhoan_vaitro"),
    )


# 2. Thực thể Danh mục
class DanhMuc(db.Model):
    __tablename__ = "danh_muc"

    ma_danh_muc = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ten_danh_muc = db.Column(db.Unicode(100), unique=True, nullable=False)
    mo_ta = db.Column(db.Unicode(255))
    trang_thai = db.Column(db.Boolean, nullable=False, default=True)

    san_phams = db.relationship("SanPham", backref="danh_muc", lazy=True)


# 3. Thực thể Sản phẩm
class SanPham(db.Model):
    __tablename__ = "san_pham"

    ma_san_pham = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ma_danh_muc = db.Column(db.Integer, db.ForeignKey("danh_muc.ma_danh_muc"), nullable=False)
    ten_san_pham = db.Column(db.Unicode(150), nullable=False)
    mo_ta = db.Column(db.UnicodeText)
    hinh_anh = db.Column(db.Unicode(255), default="arduino.jpg")
    gia_ban = db.Column(db.Numeric(18, 2), nullable=False)
    don_vi_tinh = db.Column(db.Unicode(30), nullable=False, default="Cái")
    so_luong_ton = db.Column(db.Integer, nullable=False, default=0)
    trang_thai = db.Column(db.Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("gia_ban >= 0", name="ck_sanpham_giaban"),
        CheckConstraint("so_luong_ton >= 0", name="ck_sanpham_tonkho"),
    )


# 4. Thực thể Giỏ hàng (gộp trực tiếp Tài khoản - Sản phẩm)
class GioHang(db.Model):
    __tablename__ = "gio_hang"

    ma_gio_hang = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ma_tai_khoan = db.Column(db.Integer, db.ForeignKey("tai_khoan.ma_tai_khoan"), nullable=False)
    ma_san_pham = db.Column(db.Integer, db.ForeignKey("san_pham.ma_san_pham"), nullable=False)
    so_luong = db.Column(db.Integer, nullable=False, default=1)

    tai_khoan = db.relationship("TaiKhoan", backref=db.backref("gio_hangs", cascade="all, delete-orphan"))
    san_pham = db.relationship("SanPham")

    __table_args__ = (
        UniqueConstraint("ma_tai_khoan", "ma_san_pham", name="uq_giohang_taikhoan_sanpham"),
        CheckConstraint("so_luong > 0", name="ck_giohang_soluong"),
    )


# 5. Thực thể Đơn hàng (kiêm chứng từ Xuất kho + áp dụng Voucher)
class DonHang(db.Model):
    __tablename__ = "don_hang"

    ma_don_hang = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ma_tai_khoan = db.Column(db.Integer, db.ForeignKey("tai_khoan.ma_tai_khoan"), nullable=False)
    nguoi_xuat_id = db.Column(db.Integer, db.ForeignKey("tai_khoan.ma_tai_khoan"), nullable=True)
    ngay_dat = db.Column(db.DateTime, nullable=False, default=datetime.now)
    ngay_xuat = db.Column(db.DateTime, nullable=True)
    ma_voucher = db.Column(db.Unicode(30), nullable=True)
    so_tien_giam = db.Column(db.Numeric(18, 2), nullable=False, default=0)
    tong_tien = db.Column(db.Numeric(18, 2), nullable=False, default=0)
    nguoi_nhan = db.Column(db.Unicode(100), nullable=False)
    sdt_nguoi_nhan = db.Column(db.Unicode(15), nullable=False)
    dia_chi_giao = db.Column(db.Unicode(255), nullable=False)
    phuong_thuc_tt = db.Column(db.Unicode(30), nullable=False, default="COD")
    trang_thai = db.Column(db.Unicode(30), nullable=False, default="ChoXacNhan")
    ghi_chu = db.Column(db.Unicode(500))

    tai_khoan = db.relationship("TaiKhoan", foreign_keys=[ma_tai_khoan])
    nguoi_xuat = db.relationship("TaiKhoan", foreign_keys=[nguoi_xuat_id])
    chi_tiets = db.relationship(
        "ChiTietDonHang",
        backref="don_hang",
        cascade="all, delete-orphan",
        lazy=True,
    )

    __table_args__ = (
        CheckConstraint(
            "trang_thai IN ('ChoXacNhan', 'DangGiao', 'DaGiao', 'DaHuy')",
            name="ck_donhang_trangthai",
        ),
    )


# 6. Thực thể Chi tiết đơn hàng
class ChiTietDonHang(db.Model):
    __tablename__ = "chi_tiet_don_hang"

    ma_chi_tiet = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ma_don_hang = db.Column(db.Integer, db.ForeignKey("don_hang.ma_don_hang"), nullable=False)
    ma_san_pham = db.Column(db.Integer, db.ForeignKey("san_pham.ma_san_pham"), nullable=False)
    so_luong = db.Column(db.Integer, nullable=False)
    don_gia = db.Column(db.Numeric(18, 2), nullable=False)
    thanh_tien = db.Column(db.Numeric(18, 2), nullable=False)

    san_pham = db.relationship("SanPham")

    __table_args__ = (
        CheckConstraint("so_luong > 0", name="ck_ctdh_soluong"),
        CheckConstraint("don_gia >= 0", name="ck_ctdh_dongia"),
    )


# 7. Thực thể Phiếu nhập (tích hợp thông tin Nhà cung cấp)
class PhieuNhap(db.Model):
    __tablename__ = "phieu_nhap"

    ma_phieu_nhap = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ten_nha_cung_cap = db.Column(db.Unicode(150), nullable=False)
    sdt_nha_cung_cap = db.Column(db.Unicode(15))
    dia_chi_ncc = db.Column(db.Unicode(255))
    ma_tai_khoan = db.Column(db.Integer, db.ForeignKey("tai_khoan.ma_tai_khoan"), nullable=False)
    ngay_nhap = db.Column(db.DateTime, nullable=False, default=datetime.now)
    tong_tien = db.Column(db.Numeric(18, 2), nullable=False, default=0)
    ghi_chu = db.Column(db.Unicode(500))

    nguoi_lap = db.relationship("TaiKhoan")
    chi_tiets = db.relationship(
        "ChiTietPhieuNhap",
        backref="phieu_nhap",
        cascade="all, delete-orphan",
        lazy=True,
    )


# 8. Thực thể Chi tiết phiếu nhập
class ChiTietPhieuNhap(db.Model):
    __tablename__ = "chi_tiet_phieu_nhap"

    ma_ct_nhap = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ma_phieu_nhap = db.Column(db.Integer, db.ForeignKey("phieu_nhap.ma_phieu_nhap"), nullable=False)
    ma_san_pham = db.Column(db.Integer, db.ForeignKey("san_pham.ma_san_pham"), nullable=False)
    so_luong_nhap = db.Column(db.Integer, nullable=False)
    don_gia_nhap = db.Column(db.Numeric(18, 2), nullable=False)
    thanh_tien = db.Column(db.Numeric(18, 2), nullable=False)

    san_pham = db.relationship("SanPham")

    __table_args__ = (
        CheckConstraint("so_luong_nhap > 0", name="ck_ctpn_soluong"),
        CheckConstraint("don_gia_nhap >= 0", name="ck_ctpn_dongia"),
    )


# 9. Thực thể mở rộng: Mã giảm giá / Voucher ưu đãi
class MaGiamGia(db.Model):
    __tablename__ = "ma_giam_gia"

    ma_voucher_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ma_code = db.Column(db.Unicode(30), unique=True, nullable=False)
    mo_ta = db.Column(db.Unicode(255))
    loai_giam = db.Column(db.Unicode(20), nullable=False, default="PHAN_TRAM")
    gia_tri = db.Column(db.Numeric(18, 2), nullable=False)
    don_toi_thieu = db.Column(db.Numeric(18, 2), nullable=False, default=0)
    giam_toi_da = db.Column(db.Numeric(18, 2), nullable=True)
    so_luong_con = db.Column(db.Integer, nullable=False, default=100)
    da_su_dung = db.Column(db.Integer, nullable=False, default=0)
    han_su_dung = db.Column(db.DateTime, nullable=True)
    trang_thai = db.Column(db.Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("loai_giam IN ('PHAN_TRAM', 'TIEN_MAT')", name="ck_voucher_loai"),
        CheckConstraint("gia_tri > 0", name="ck_voucher_giatri"),
        CheckConstraint("so_luong_con >= 0", name="ck_voucher_soluong"),
    )

    def tinh_muc_giam(self, tam_tinh: Decimal) -> tuple[Decimal, str | None]:
        """Kiểm tra điều kiện và trả về (so_tien_giam, thong_bao_loi_neu_co)."""
        if not self.trang_thai:
            return Decimal("0"), "Mã giảm giá này hiện đang tạm ngưng."
        if self.so_luong_con <= 0:
            return Decimal("0"), "Mã giảm giá này đã hết lượt sử dụng."
        if self.han_su_dung and datetime.now() > self.han_su_dung:
            return Decimal("0"), "Mã giảm giá này đã hết hạn sử dụng."

        toi_thieu = Decimal(str(self.don_toi_thieu or 0))
        if tam_tinh < toi_thieu:
            thieu = int(toi_thieu - tam_tinh)
            return Decimal("0"), f"Đơn hàng cần tối thiểu {int(toi_thieu):,} ₫ (mua thêm {thieu:,} ₫) để áp dụng mã này.".replace(",", ".")

        gt = Decimal(str(self.gia_tri))
        if self.loai_giam == "PHAN_TRAM":
            muc_giam = (tam_tinh * gt / Decimal("100")).quantize(Decimal("1"))
            if self.giam_toi_da is not None and Decimal(str(self.giam_toi_da)) > 0:
                muc_giam = min(muc_giam, Decimal(str(self.giam_toi_da)))
        else:
            muc_giam = gt

        muc_giam = min(muc_giam, tam_tinh)
        return muc_giam, None


# 10. Thực thể mở rộng: Đánh giá 5 sao & Hỏi đáp kỹ thuật sản phẩm
class DanhGia(db.Model):
    __tablename__ = "danh_gia"

    ma_danh_gia = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ma_san_pham = db.Column(db.Integer, db.ForeignKey("san_pham.ma_san_pham"), nullable=False)
    ma_tai_khoan = db.Column(db.Integer, db.ForeignKey("tai_khoan.ma_tai_khoan"), nullable=False)
    so_sao = db.Column(db.Integer, nullable=False, default=5)
    noi_dung = db.Column(db.Unicode(1000), nullable=False)
    phan_hoi_admin = db.Column(db.Unicode(1000), nullable=True)
    da_mua_hang = db.Column(db.Boolean, nullable=False, default=False)
    trang_thai = db.Column(db.Boolean, nullable=False, default=True)
    ngay_tao = db.Column(db.DateTime, nullable=False, default=datetime.now)

    san_pham = db.relationship("SanPham", backref=db.backref("danh_gias", cascade="all, delete-orphan", lazy=True))
    tai_khoan = db.relationship("TaiKhoan", backref=db.backref("danh_gias", cascade="all, delete-orphan", lazy=True))

    __table_args__ = (
        CheckConstraint("so_sao >= 1 AND so_sao <= 5", name="ck_danhgia_sosao"),
    )
