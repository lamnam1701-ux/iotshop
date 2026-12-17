from datetime import datetime, time as dt_time
from decimal import Decimal, InvalidOperation
from functools import wraps
import io
import os
import time
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import func, or_
from werkzeug.utils import secure_filename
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

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        ma_tk = session.get("ma_tai_khoan")
        if not ma_tk:
            flash("Vui lòng đăng nhập bằng tài khoản Quản trị viên.", "warning")
            return redirect(url_for("tai_khoan.dang_nhap", next=request.path))

        tk = db.session.get(TaiKhoan, ma_tk)
        if not tk or not tk.trang_thai or tk.vai_tro != "Admin":
            abort(403)
        return f(*args, **kwargs)

    return decorated_function


def _ds_anh_co_san() -> list[str]:
    folder = current_app.config["UPLOAD_FOLDER"]
    exts = current_app.config["ALLOWED_EXTENSIONS"]
    if not os.path.isdir(folder):
        return []
    files = [
        fn
        for fn in os.listdir(folder)
        if "." in fn and fn.rsplit(".", 1)[1].lower() in exts
    ]
    return sorted(files)


def _luu_anh_san_pham(file_storage) -> str | None:
    if not file_storage or not file_storage.filename:
        return None
    filename = secure_filename(file_storage.filename)
    if "." not in filename:
        return None
    ext = filename.rsplit(".", 1)[1].lower()
    if ext not in current_app.config["ALLOWED_EXTENSIONS"]:
        return None
    new_name = f"sp_{int(time.time() * 1000)}_{filename}"
    save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], new_name)
    file_storage.save(save_path)
    return new_name


def _parse_date_range(tu_ngay_str: str, den_ngay_str: str):
    dt_tu = None
    dt_den = None
    if tu_ngay_str:
        try:
            d = datetime.strptime(tu_ngay_str, "%Y-%m-%d").date()
            dt_tu = datetime.combine(d, dt_time.min)
        except ValueError:
            pass
    if den_ngay_str:
        try:
            d = datetime.strptime(den_ngay_str, "%Y-%m-%d").date()
            dt_den = datetime.combine(d, dt_time.max)
        except ValueError:
            pass
    return dt_tu, dt_den


# ---------------------------------------------------------------------------
# 1. DASHBOARD QUẢN TRỊ (8 THẺ THỐNG KÊ, BIỂU ĐỒ, 5 ĐƠN MỚI NHẤT, 10 SP TỒN THẤP)
# ---------------------------------------------------------------------------
@admin_bp.route("/")
@admin_required
def index():
    tong_san_pham = SanPham.query.count()
    tong_danh_muc = DanhMuc.query.count()
    tong_khach_hang = TaiKhoan.query.filter_by(vai_tro="KhachHang").count()
    don_cho_xac_nhan = DonHang.query.filter_by(trang_thai="ChoXacNhan").count()
    don_dang_giao = DonHang.query.filter_by(trang_thai="DangGiao").count()
    don_da_giao = DonHang.query.filter_by(trang_thai="DaGiao").count()
    don_da_huy = DonHang.query.filter_by(trang_thai="DaHuy").count()
    sp_sap_het = SanPham.query.filter(SanPham.so_luong_ton.between(1, 10)).count()
    sp_het_hang = SanPham.query.filter(SanPham.so_luong_ton == 0).count()

    doanh_thu_da_giao = (
        db.session.query(func.coalesce(func.sum(DonHang.tong_tien), 0))
        .filter(DonHang.trang_thai == "DaGiao")
        .scalar()
        or 0
    )

    don_moi_nhat = DonHang.query.order_by(DonHang.ngay_dat.desc(), DonHang.ma_don_hang.desc()).limit(5).all()
    sp_ton_thap = (
        SanPham.query.filter(SanPham.so_luong_ton <= 10)
        .order_by(SanPham.so_luong_ton.asc(), SanPham.ma_san_pham.asc())
        .limit(10)
        .all()
    )

    # Dữ liệu biểu đồ Top 5 linh kiện bán chạy nhất
    top_sp_rows = (
        db.session.query(
            SanPham.ten_san_pham,
            func.coalesce(func.sum(ChiTietDonHang.so_luong), 0).label("tong_ban"),
        )
        .join(ChiTietDonHang, ChiTietDonHang.ma_san_pham == SanPham.ma_san_pham)
        .join(DonHang, DonHang.ma_don_hang == ChiTietDonHang.ma_don_hang)
        .filter(DonHang.trang_thai != "DaHuy")
        .group_by(SanPham.ma_san_pham, SanPham.ten_san_pham)
        .order_by(func.sum(ChiTietDonHang.so_luong).desc())
        .limit(5)
        .all()
    )
    chart_top_labels = [ten[:26] + ("…" if len(ten) > 26 else "") for ten, _ in top_sp_rows]
    chart_top_values = [int(sl) for _, sl in top_sp_rows]

    chart_status_values = [don_cho_xac_nhan, don_dang_giao, don_da_giao, don_da_huy]

    thong_ke = {
        "tong_san_pham": tong_san_pham,
        "tong_danh_muc": tong_danh_muc,
        "tong_khach_hang": tong_khach_hang,
        "don_cho_xac_nhan": don_cho_xac_nhan,
        "don_da_giao": don_da_giao,
        "sp_sap_het": sp_sap_het,
        "sp_het_hang": sp_het_hang,
        "doanh_thu_da_giao": doanh_thu_da_giao,
    }
    return render_template(
        "admin/index.html",
        thong_ke=thong_ke,
        don_moi_nhat=don_moi_nhat,
        sp_ton_thap=sp_ton_thap,
        chart_top_labels=chart_top_labels,
        chart_top_values=chart_top_values,
        chart_status_values=chart_status_values,
    )


# ---------------------------------------------------------------------------
# 2. QUẢN LÝ SẢN PHẨM (TÌM KIẾM, THÊM, SỬA, UPLOAD/CHỌN ẢNH, ẨN/NGỪNG BÁN)
# ---------------------------------------------------------------------------
@admin_bp.route("/san-pham")
@admin_required
def san_pham_list():
    tu_khoa = request.args.get("q", "").strip()
    ma_danh_muc = request.args.get("danh_muc", type=int)
    loc_ton = request.args.get("loc_ton", "")

    query = SanPham.query
    if tu_khoa:
        query = query.filter(SanPham.ten_san_pham.ilike(f"%{tu_khoa}%"))
    if ma_danh_muc:
        query = query.filter(SanPham.ma_danh_muc == ma_danh_muc)
    if loc_ton == "sap_het":
        query = query.filter(SanPham.so_luong_ton.between(1, 10))
    elif loc_ton == "het_hang":
        query = query.filter(SanPham.so_luong_ton == 0)

    ds_sp = query.order_by(SanPham.ma_san_pham.desc()).all()
    danh_mucs = DanhMuc.query.order_by(DanhMuc.ma_danh_muc.asc()).all()
    return render_template(
        "admin/san_pham_list.html",
        ds_sp=ds_sp,
        danh_mucs=danh_mucs,
        tu_khoa=tu_khoa,
        ma_danh_muc=ma_danh_muc,
        loc_ton=loc_ton,
    )


@admin_bp.route("/san-pham/them", methods=["GET", "POST"])
@admin_required
def san_pham_them():
    danh_mucs = DanhMuc.query.order_by(DanhMuc.ma_danh_muc.asc()).all()
    ds_anh = _ds_anh_co_san()

    if request.method == "POST":
        ten = request.form.get("ten_san_pham", "").strip()
        ma_dm = request.form.get("ma_danh_muc", type=int)
        don_vi = request.form.get("don_vi_tinh", "Cái").strip() or "Cái"
        mo_ta = request.form.get("mo_ta", "").strip()
        so_luong_ton = request.form.get("so_luong_ton", 0, type=int)
        trang_thai = request.form.get("trang_thai") == "1"
        anh_chon_san = request.form.get("anh_co_san", "").strip()

        try:
            gia_ban = Decimal(request.form.get("gia_ban", "0").strip())
        except InvalidOperation:
            gia_ban = Decimal("-1")

        if not ten or not ma_dm or gia_ban < 0 or so_luong_ton is None or so_luong_ton < 0:
            flash("Vui lòng nhập đầy đủ tên sản phẩm, danh mục, giá bán >= 0 và tồn kho >= 0.", "danger")
            return render_template("admin/san_pham_form.html", sp=None, danh_mucs=danh_mucs, ds_anh=ds_anh)

        file_anh = request.files.get("file_anh")
        ten_anh = _luu_anh_san_pham(file_anh)
        if file_anh and file_anh.filename and not ten_anh:
            flash("Định dạng ảnh không hợp lệ (chỉ chấp nhận png, jpg, jpeg, webp, svg).", "danger")
            return render_template("admin/san_pham_form.html", sp=None, danh_mucs=danh_mucs, ds_anh=ds_anh)

        if not ten_anh:
            ten_anh = anh_chon_san if anh_chon_san in ds_anh else "arduino.jpg"

        sp_moi = SanPham(
            ten_san_pham=ten,
            ma_danh_muc=ma_dm,
            gia_ban=gia_ban,
            don_vi_tinh=don_vi,
            so_luong_ton=so_luong_ton,
            mo_ta=mo_ta,
            hinh_anh=ten_anh,
            trang_thai=trang_thai,
        )
        db.session.add(sp_moi)
        db.session.commit()
        flash(f"Đã thêm sản phẩm '{sp_moi.ten_san_pham}' thành công.", "success")
        return redirect(url_for("admin.san_pham_list"))

    return render_template("admin/san_pham_form.html", sp=None, danh_mucs=danh_mucs, ds_anh=ds_anh)


@admin_bp.route("/san-pham/sua/<int:ma_san_pham>", methods=["GET", "POST"])
@admin_required
def san_pham_sua(ma_san_pham: int):
    sp = db.session.get(SanPham, ma_san_pham)
    if not sp:
        abort(404)
    danh_mucs = DanhMuc.query.order_by(DanhMuc.ma_danh_muc.asc()).all()
    ds_anh = _ds_anh_co_san()

    if request.method == "POST":
        ten = request.form.get("ten_san_pham", "").strip()
        ma_dm = request.form.get("ma_danh_muc", type=int)
        don_vi = request.form.get("don_vi_tinh", "Cái").strip() or "Cái"
        mo_ta = request.form.get("mo_ta", "").strip()
        so_luong_ton = request.form.get("so_luong_ton", sp.so_luong_ton, type=int)
        trang_thai = request.form.get("trang_thai") == "1"
        anh_chon_san = request.form.get("anh_co_san", "").strip()

        try:
            gia_ban = Decimal(request.form.get("gia_ban", "0").strip())
        except InvalidOperation:
            gia_ban = Decimal("-1")

        if not ten or not ma_dm or gia_ban < 0 or so_luong_ton is None or so_luong_ton < 0:
            flash("Thông tin cập nhật không hợp lệ.", "danger")
            return render_template("admin/san_pham_form.html", sp=sp, danh_mucs=danh_mucs, ds_anh=ds_anh)

        file_anh = request.files.get("file_anh")
        if file_anh and file_anh.filename:
            ten_anh = _luu_anh_san_pham(file_anh)
            if not ten_anh:
                flash("Định dạng ảnh tải lên không hợp lệ.", "danger")
                return render_template("admin/san_pham_form.html", sp=sp, danh_mucs=danh_mucs, ds_anh=ds_anh)
            sp.hinh_anh = ten_anh
        elif anh_chon_san in ds_anh:
            sp.hinh_anh = anh_chon_san

        sp.ten_san_pham = ten
        sp.ma_danh_muc = ma_dm
        sp.gia_ban = gia_ban
        sp.don_vi_tinh = don_vi
        sp.so_luong_ton = so_luong_ton
        sp.mo_ta = mo_ta
        sp.trang_thai = trang_thai
        db.session.commit()
        flash(f"Đã cập nhật sản phẩm '{sp.ten_san_pham}'.", "success")
        return redirect(url_for("admin.san_pham_list"))

    return render_template("admin/san_pham_form.html", sp=sp, danh_mucs=danh_mucs, ds_anh=ds_anh)


@admin_bp.route("/san-pham/trang-thai/<int:ma_san_pham>", methods=["POST"])
@admin_required
def san_pham_trang_thai(ma_san_pham: int):
    sp = db.session.get(SanPham, ma_san_pham)
    if not sp:
        abort(404)
    sp.trang_thai = not sp.trang_thai
    db.session.commit()
    tt_text = "mở bán lại" if sp.trang_thai else "ẩn / ngừng bán"
    flash(f"Đã {tt_text} sản phẩm '{sp.ten_san_pham}'.", "info")
    return redirect(url_for("admin.san_pham_list"))


@admin_bp.route("/san-pham/xoa/<int:ma_san_pham>", methods=["POST"])
@admin_required
def san_pham_xoa(ma_san_pham: int):
    sp = db.session.get(SanPham, ma_san_pham)
    if not sp:
        abort(404)

    da_co_don = ChiTietDonHang.query.filter_by(ma_san_pham=ma_san_pham).first() is not None
    da_co_nhap = ChiTietPhieuNhap.query.filter_by(ma_san_pham=ma_san_pham).first() is not None

    if da_co_don or da_co_nhap:
        sp.trang_thai = False
        GioHang.query.filter_by(ma_san_pham=ma_san_pham).delete()
        db.session.commit()
        flash(
            f"Sản phẩm '{sp.ten_san_pham}' đã có lịch sử giao dịch nên được chuyển sang trạng thái Ngừng bán để bảo toàn chứng từ.",
            "warning",
        )
    else:
        GioHang.query.filter_by(ma_san_pham=ma_san_pham).delete()
        db.session.delete(sp)
        db.session.commit()
        flash(f"Đã xóa hẳn sản phẩm '{sp.ten_san_pham}'.", "success")

    return redirect(url_for("admin.san_pham_list"))


# ---------------------------------------------------------------------------
# 3. QUẢN LÝ DANH MỤC
# ---------------------------------------------------------------------------
@admin_bp.route("/danh-muc", methods=["GET", "POST"])
@admin_required
def danh_muc_list():
    if request.method == "POST":
        ten = request.form.get("ten_danh_muc", "").strip()
        mo_ta = request.form.get("mo_ta", "").strip()
        if not ten:
            flash("Tên danh mục không được để trống.", "danger")
        elif DanhMuc.query.filter(func.lower(DanhMuc.ten_danh_muc) == ten.lower()).first():
            flash("Tên danh mục này đã tồn tại.", "warning")
        else:
            db.session.add(DanhMuc(ten_danh_muc=ten, mo_ta=mo_ta, trang_thai=True))
            db.session.commit()
            flash(f"Đã thêm danh mục '{ten}'.", "success")
        return redirect(url_for("admin.danh_muc_list"))

    danh_mucs = DanhMuc.query.order_by(DanhMuc.ma_danh_muc.asc()).all()
    return render_template("admin/danh_muc.html", danh_mucs=danh_mucs)


@admin_bp.route("/danh-muc/sua/<int:ma_danh_muc>", methods=["POST"])
@admin_required
def danh_muc_sua(ma_danh_muc: int):
    dm = db.session.get(DanhMuc, ma_danh_muc)
    if not dm:
        abort(404)
    ten = request.form.get("ten_danh_muc", "").strip()
    mo_ta = request.form.get("mo_ta", "").strip()
    trung = DanhMuc.query.filter(
        func.lower(DanhMuc.ten_danh_muc) == ten.lower(),
        DanhMuc.ma_danh_muc != ma_danh_muc,
    ).first()
    if not ten or trung:
        flash("Tên danh mục trống hoặc bị trùng.", "danger")
    else:
        dm.ten_danh_muc = ten
        dm.mo_ta = mo_ta
        db.session.commit()
        flash("Đã cập nhật danh mục.", "success")
    return redirect(url_for("admin.danh_muc_list"))


@admin_bp.route("/danh-muc/trang-thai/<int:ma_danh_muc>", methods=["POST"])
@admin_required
def danh_muc_trang_thai(ma_danh_muc: int):
    dm = db.session.get(DanhMuc, ma_danh_muc)
    if not dm:
        abort(404)
    dm.trang_thai = not dm.trang_thai
    db.session.commit()
    flash(f"Đã cập nhật trạng thái hiển thị của danh mục '{dm.ten_danh_muc}'.", "info")
    return redirect(url_for("admin.danh_muc_list"))


# ---------------------------------------------------------------------------
# 4. QUẢN LÝ TÀI KHOẢN & PHÂN QUYỀN
# ---------------------------------------------------------------------------
@admin_bp.route("/tai-khoan")
@admin_required
def tai_khoan_list():
    tu_khoa = request.args.get("q", "").strip()
    vai_tro_loc = request.args.get("vai_tro", "").strip()

    query = TaiKhoan.query
    if tu_khoa:
        kw = f"%{tu_khoa}%"
        query = query.filter(
            or_(
                TaiKhoan.ho_ten.ilike(kw),
                TaiKhoan.email.ilike(kw),
                TaiKhoan.sdt.ilike(kw),
            )
        )
    if vai_tro_loc in ("KhachHang", "Admin"):
        query = query.filter_by(vai_tro=vai_tro_loc)

    ds_tk = query.order_by(TaiKhoan.ma_tai_khoan.asc()).all()
    return render_template(
        "admin/tai_khoan.html",
        ds_tk=ds_tk,
        tu_khoa=tu_khoa,
        vai_tro_loc=vai_tro_loc,
    )


@admin_bp.route("/tai-khoan/cap-nhat/<int:ma_tai_khoan>", methods=["POST"])
@admin_required
def tai_khoan_cap_nhat(ma_tai_khoan: int):
    tk = db.session.get(TaiKhoan, ma_tai_khoan)
    if not tk:
        abort(404)

    if tk.ma_tai_khoan == session.get("ma_tai_khoan"):
        flash("Không thể tự hạ quyền hoặc khóa tài khoản Admin đang đăng nhập.", "warning")
        return redirect(url_for("admin.tai_khoan_list"))

    vai_tro = request.form.get("vai_tro", tk.vai_tro)
    trang_thai = request.form.get("trang_thai") == "1"
    if vai_tro in ("KhachHang", "Admin"):
        tk.vai_tro = vai_tro
    tk.trang_thai = trang_thai
    db.session.commit()
    flash(f"Đã cập nhật quyền/trạng thái cho tài khoản {tk.email}.", "success")
    return redirect(url_for("admin.tai_khoan_list"))


# ---------------------------------------------------------------------------
# 5. QUẢN LÝ ĐƠN HÀNG & XUẤT KHO + IN PHIẾU XUẤT KHO A4
# ---------------------------------------------------------------------------
@admin_bp.route("/don-hang")
@admin_required
def don_hang_list():
    trang_thai = request.args.get("trang_thai", "").strip()
    tu_khoa = request.args.get("q", "").strip()

    query = DonHang.query
    if trang_thai in ("ChoXacNhan", "DangGiao", "DaGiao", "DaHuy"):
        query = query.filter_by(trang_thai=trang_thai)

    if tu_khoa:
        ma_so = tu_khoa.lstrip("#")
        if ma_so.isdigit():
            query = query.filter(
                or_(
                    DonHang.ma_don_hang == int(ma_so),
                    DonHang.sdt_nguoi_nhan.ilike(f"%{tu_khoa}%"),
                )
            )
        else:
            kw = f"%{tu_khoa}%"
            query = query.filter(
                or_(
                    DonHang.nguoi_nhan.ilike(kw),
                    DonHang.sdt_nguoi_nhan.ilike(kw),
                    DonHang.dia_chi_giao.ilike(kw),
                )
            )

    ds_don = query.order_by(DonHang.ngay_dat.desc(), DonHang.ma_don_hang.desc()).all()
    return render_template(
        "admin/don_hang_list.html",
        ds_don=ds_don,
        trang_thai_loc=trang_thai,
        tu_khoa=tu_khoa,
    )


@admin_bp.route("/don-hang/<int:ma_don_hang>")
@admin_required
def don_hang_chi_tiet(ma_don_hang: int):
    don = db.session.get(DonHang, ma_don_hang)
    if not don:
        abort(404)
    return render_template("admin/don_hang_chi_tiet.html", don=don)


@admin_bp.route("/don-hang/<int:ma_don_hang>/in-phieu")
@admin_required
def don_hang_in_phieu(ma_don_hang: int):
    don = db.session.get(DonHang, ma_don_hang)
    if not don:
        abort(404)
    return render_template("admin/in_phieu_xuat.html", don=don, ngay_in=datetime.now())


@admin_bp.route("/don-hang/<int:ma_don_hang>/trang-thai", methods=["POST"])
@admin_required
def don_hang_trang_thai(ma_don_hang: int):
    don = db.session.get(DonHang, ma_don_hang)
    if not don:
        abort(404)

    tt_moi = request.form.get("trang_thai_moi", "")
    tt_cu = don.trang_thai

    if tt_cu in ("DaGiao", "DaHuy"):
        flash("Đơn hàng đã hoàn tất hoặc đã hủy, không thể thay đổi trạng thái.", "warning")
        return redirect(url_for("admin.don_hang_chi_tiet", ma_don_hang=ma_don_hang))

    if tt_moi not in ("DangGiao", "DaGiao", "DaHuy"):
        flash("Trạng thái chuyển đổi không hợp lệ.", "danger")
        return redirect(url_for("admin.don_hang_chi_tiet", ma_don_hang=ma_don_hang))

    if tt_moi in ("DangGiao", "DaGiao"):
        # Quy ước kho: tồn kho đã trừ lúc đặt hàng nên khi xuất giao KHÔNG trừ lần 2
        if not don.ngay_xuat:
            don.ngay_xuat = datetime.now()
            don.nguoi_xuat_id = session["ma_tai_khoan"]
        don.trang_thai = tt_moi
        db.session.commit()
        flash(
            f"Đã cập nhật đơn #{don.ma_don_hang} sang '{tt_moi}' và ghi nhận chứng từ xuất kho (không trừ kho lần 2).",
            "success",
        )
    elif tt_moi == "DaHuy":
        for ct in don.chi_tiets:
            ct.san_pham.so_luong_ton += ct.so_luong
        don.trang_thai = "DaHuy"
        db.session.commit()
        flash(f"Đã hủy đơn #{don.ma_don_hang} và hoàn lại tồn kho cho các sản phẩm.", "info")

    return redirect(url_for("admin.don_hang_chi_tiet", ma_don_hang=ma_don_hang))


# ---------------------------------------------------------------------------
# 6. QUẢN LÝ PHIẾU NHẬP KHO + GỢI Ý NCC + IN PHIẾU NHẬP A4
# ---------------------------------------------------------------------------
@admin_bp.route("/phieu-nhap")
@admin_required
def phieu_nhap_list():
    tu_khoa = request.args.get("q", "").strip()
    query = PhieuNhap.query
    if tu_khoa:
        kw = f"%{tu_khoa}%"
        query = query.filter(
            or_(
                PhieuNhap.ten_nha_cung_cap.ilike(kw),
                PhieuNhap.sdt_nha_cung_cap.ilike(kw),
                PhieuNhap.ghi_chu.ilike(kw),
            )
        )
    ds_pn = query.order_by(PhieuNhap.ngay_nhap.desc(), PhieuNhap.ma_phieu_nhap.desc()).all()
    return render_template("admin/phieu_nhap_list.html", ds_pn=ds_pn, tu_khoa=tu_khoa)


def _lay_ncc_gan_day() -> list[dict]:
    rows = PhieuNhap.query.order_by(PhieuNhap.ma_phieu_nhap.desc()).limit(20).all()
    seen = set()
    nccs = []
    for r in rows:
        key = r.ten_nha_cung_cap.strip().lower()
        if key not in seen:
            seen.add(key)
            nccs.append(
                {
                    "ten": r.ten_nha_cung_cap,
                    "sdt": r.sdt_nha_cung_cap or "",
                    "dia_chi": r.dia_chi_ncc or "",
                }
            )
    return nccs


@admin_bp.route("/phieu-nhap/tao", methods=["GET", "POST"])
@admin_required
def phieu_nhap_tao():
    ds_sp = SanPham.query.order_by(SanPham.ten_san_pham.asc()).all()
    ncc_goi_y = _lay_ncc_gan_day()

    if request.method == "POST":
        ten_ncc = request.form.get("ten_nha_cung_cap", "").strip()
        sdt_ncc = request.form.get("sdt_nha_cung_cap", "").strip()
        dia_chi_ncc = request.form.get("dia_chi_ncc", "").strip()
        ghi_chu = request.form.get("ghi_chu", "").strip()

        ma_sps = request.form.getlist("ma_san_pham[]")
        so_luongs = request.form.getlist("so_luong_nhap[]")
        don_gias = request.form.getlist("don_gia_nhap[]")

        if not ten_ncc:
            flash("Vui lòng nhập tên nhà cung cấp.", "danger")
            return render_template("admin/phieu_nhap_tao.html", ds_sp=ds_sp, ncc_goi_y=ncc_goi_y)

        # Gộp tự động nếu người lập chọn trùng cùng một sản phẩm và đơn giá trên nhiều dòng
        gop_map: dict[tuple[int, Decimal], int] = {}
        for m_str, sl_str, dg_str in zip(ma_sps, so_luongs, don_gias):
            if not m_str:
                continue
            try:
                ma_sp = int(m_str)
                sl = int(sl_str)
                dg = Decimal(dg_str)
            except (ValueError, InvalidOperation):
                flash("Số lượng hoặc đơn giá nhập không hợp lệ.", "danger")
                return render_template("admin/phieu_nhap_tao.html", ds_sp=ds_sp, ncc_goi_y=ncc_goi_y)

            if sl <= 0 or dg < 0:
                flash("Số lượng nhập phải > 0 và đơn giá nhập >= 0.", "danger")
                return render_template("admin/phieu_nhap_tao.html", ds_sp=ds_sp, ncc_goi_y=ncc_goi_y)
            gop_map[(ma_sp, dg)] = gop_map.get((ma_sp, dg), 0) + sl

        if not gop_map:
            flash("Phiếu nhập phải có ít nhất 1 dòng linh kiện hợp lệ.", "warning")
            return render_template("admin/phieu_nhap_tao.html", ds_sp=ds_sp, ncc_goi_y=ncc_goi_y)

        pn = PhieuNhap(
            ten_nha_cung_cap=ten_ncc,
            sdt_nha_cung_cap=sdt_ncc or None,
            dia_chi_ncc=dia_chi_ncc or None,
            ma_tai_khoan=session["ma_tai_khoan"],
            ghi_chu=ghi_chu or None,
        )
        db.session.add(pn)
        db.session.flush()

        tong_tien = Decimal("0")
        for (ma_sp, dg), sl in gop_map.items():
            sp = db.session.get(SanPham, ma_sp)
            if not sp:
                db.session.rollback()
                flash("Có sản phẩm không tồn tại trong hệ thống.", "danger")
                return render_template("admin/phieu_nhap_tao.html", ds_sp=ds_sp, ncc_goi_y=ncc_goi_y)

            tt = dg * sl
            tong_tien += tt
            sp.so_luong_ton += sl

            db.session.add(
                ChiTietPhieuNhap(
                    ma_phieu_nhap=pn.ma_phieu_nhap,
                    ma_san_pham=sp.ma_san_pham,
                    so_luong_nhap=sl,
                    don_gia_nhap=dg,
                    thanh_tien=tt,
                )
            )

        pn.tong_tien = tong_tien
        db.session.commit()
        flash(f"Đã lập phiếu nhập #PN{pn.ma_phieu_nhap} và cộng tồn kho thành công!", "success")
        return redirect(url_for("admin.phieu_nhap_chi_tiet", ma_phieu_nhap=pn.ma_phieu_nhap))

    return render_template("admin/phieu_nhap_tao.html", ds_sp=ds_sp, ncc_goi_y=ncc_goi_y)


@admin_bp.route("/phieu-nhap/<int:ma_phieu_nhap>")
@admin_required
def phieu_nhap_chi_tiet(ma_phieu_nhap: int):
    pn = db.session.get(PhieuNhap, ma_phieu_nhap)
    if not pn:
        abort(404)
    return render_template("admin/phieu_nhap_chi_tiet.html", pn=pn)


@admin_bp.route("/phieu-nhap/<int:ma_phieu_nhap>/in-phieu")
@admin_required
def phieu_nhap_in_phieu(ma_phieu_nhap: int):
    pn = db.session.get(PhieuNhap, ma_phieu_nhap)
    if not pn:
        abort(404)
    return render_template("admin/in_phieu_nhap.html", pn=pn, ngay_in=datetime.now())


# ---------------------------------------------------------------------------
# 7. BÁO CÁO NHẬP - XUẤT - TỒN, LỌC THEO NGÀY & XUẤT EXCEL 3 SHEET
# ---------------------------------------------------------------------------
def _tong_hop_nhap_xuat_ton(dt_tu=None, dt_den=None):
    q_nhap = db.session.query(
        ChiTietPhieuNhap.ma_san_pham,
        func.coalesce(func.sum(ChiTietPhieuNhap.so_luong_nhap), 0),
    ).join(PhieuNhap, PhieuNhap.ma_phieu_nhap == ChiTietPhieuNhap.ma_phieu_nhap)
    if dt_tu:
        q_nhap = q_nhap.filter(PhieuNhap.ngay_nhap >= dt_tu)
    if dt_den:
        q_nhap = q_nhap.filter(PhieuNhap.ngay_nhap <= dt_den)
    nhap_map = dict(q_nhap.group_by(ChiTietPhieuNhap.ma_san_pham).all())

    q_xuat = (
        db.session.query(
            ChiTietDonHang.ma_san_pham,
            func.coalesce(func.sum(ChiTietDonHang.so_luong), 0),
        )
        .join(DonHang, DonHang.ma_don_hang == ChiTietDonHang.ma_don_hang)
        .filter(DonHang.trang_thai != "DaHuy")
    )
    if dt_tu:
        q_xuat = q_xuat.filter(DonHang.ngay_dat >= dt_tu)
    if dt_den:
        q_xuat = q_xuat.filter(DonHang.ngay_dat <= dt_den)
    xuat_map = dict(q_xuat.group_by(ChiTietDonHang.ma_san_pham).all())

    ds_sp = SanPham.query.order_by(SanPham.ma_san_pham.asc()).all()
    bang_nxt = []
    tong_gia_tri_ton = Decimal("0")

    for sp in ds_sp:
        sl_nhap = int(nhap_map.get(sp.ma_san_pham, 0))
        sl_xuat = int(xuat_map.get(sp.ma_san_pham, 0))
        gia_tri_ton = Decimal(str(sp.gia_ban)) * sp.so_luong_ton
        tong_gia_tri_ton += gia_tri_ton
        bang_nxt.append(
            {
                "sp": sp,
                "tong_nhap": sl_nhap,
                "tong_xuat": sl_xuat,
                "ton_hien_tai": sp.so_luong_ton,
                "gia_tri_ton": gia_tri_ton,
            }
        )

    q_dt = db.session.query(func.coalesce(func.sum(DonHang.tong_tien), 0)).filter(
        DonHang.trang_thai == "DaGiao"
    )
    if dt_tu:
        q_dt = q_dt.filter(DonHang.ngay_dat >= dt_tu)
    if dt_den:
        q_dt = q_dt.filter(DonHang.ngay_dat <= dt_den)
    doanh_thu_da_giao = q_dt.scalar() or 0

    q_cp = db.session.query(func.coalesce(func.sum(PhieuNhap.tong_tien), 0))
    if dt_tu:
        q_cp = q_cp.filter(PhieuNhap.ngay_nhap >= dt_tu)
    if dt_den:
        q_cp = q_cp.filter(PhieuNhap.ngay_nhap <= dt_den)
    tong_tien_nhap = q_cp.scalar() or 0

    return bang_nxt, tong_gia_tri_ton, Decimal(str(doanh_thu_da_giao)), Decimal(str(tong_tien_nhap))


@admin_bp.route("/bao-cao")
@admin_required
def bao_cao():
    tu_ngay = request.args.get("tu_ngay", "").strip()
    den_ngay = request.args.get("den_ngay", "").strip()
    dt_tu, dt_den = _parse_date_range(tu_ngay, den_ngay)

    bang_nxt, tong_gia_tri_ton, doanh_thu, tong_tien_nhap = _tong_hop_nhap_xuat_ton(dt_tu, dt_den)
    return render_template(
        "admin/bao_cao.html",
        bang_nxt=bang_nxt,
        tong_gia_tri_ton=tong_gia_tri_ton,
        doanh_thu=doanh_thu,
        tong_tien_nhap=tong_tien_nhap,
        tu_ngay=tu_ngay,
        den_ngay=den_ngay,
    )


@admin_bp.route("/bao-cao/xuat-excel")
@admin_required
def xuat_excel():
    tu_ngay = request.args.get("tu_ngay", "").strip()
    den_ngay = request.args.get("den_ngay", "").strip()
    dt_tu, dt_den = _parse_date_range(tu_ngay, den_ngay)

    bang_nxt, tong_gia_tri_ton, doanh_thu, tong_tien_nhap = _tong_hop_nhap_xuat_ton(dt_tu, dt_den)
    wb = Workbook()
    header_fill = PatternFill("solid", fgColor="0F172A")
    header_font = Font(color="FFFFFF", bold=True)

    # Sheet 1: Đối chiếu Nhập - Xuất - Tồn
    ws1 = wb.active
    ws1.title = "Nhap_Xuat_Ton"
    ws1.append(
        [
            "Mã SP",
            "Tên linh kiện IoT",
            "Danh mục",
            "ĐVT",
            "Giá bán (VNĐ)",
            "SL Nhập trong kỳ",
            "SL Đặt/Xuất trong kỳ",
            "Tồn hiện tại",
            "Giá trị tồn (VNĐ)",
            "Cảnh báo",
        ]
    )
    for cell in ws1[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for row in bang_nxt:
        sp = row["sp"]
        if sp.so_luong_ton == 0:
            canh_bao = "Hết hàng"
        elif sp.so_luong_ton <= 10:
            canh_bao = "Sắp hết"
        else:
            canh_bao = "Đủ hàng"
        ws1.append(
            [
                sp.ma_san_pham,
                sp.ten_san_pham,
                sp.danh_muc.ten_danh_muc,
                sp.don_vi_tinh,
                float(sp.gia_ban),
                row["tong_nhap"],
                row["tong_xuat"],
                row["ton_hien_tai"],
                float(row["gia_tri_ton"]),
                canh_bao,
            ]
        )

    ws1.append([])
    ws1.append(["", "Kỳ báo cáo:", f"{tu_ngay or 'Đầu kỳ'} đến {den_ngay or 'Hiện tại'}"])
    ws1.append(["", "Tổng doanh thu đơn Đã giao:", float(doanh_thu)])
    ws1.append(["", "Tổng chi phí nhập kho:", float(tong_tien_nhap)])
    ws1.append(["", "Tổng giá trị tồn kho hiện tại:", float(tong_gia_tri_ton)])

    # Sheet 2: Danh sách đơn hàng đã giao (Xuất kho)
    ws2 = wb.create_sheet(title="Don_Hang_Da_Giao")
    ws2.append(["Mã đơn", "Ngày đặt", "Ngày xuất kho", "Người duyệt xuất", "Khách nhận", "SĐT", "Tổng tiền (VNĐ)"])
    for cell in ws2[1]:
        cell.fill = header_fill
        cell.font = header_font

    q_don = DonHang.query.filter_by(trang_thai="DaGiao")
    if dt_tu:
        q_don = q_don.filter(DonHang.ngay_dat >= dt_tu)
    if dt_den:
        q_don = q_don.filter(DonHang.ngay_dat <= dt_den)
    for d in q_don.order_by(DonHang.ma_don_hang.desc()).all():
        ws2.append(
            [
                d.ma_don_hang,
                d.ngay_dat.strftime("%d/%m/%Y %H:%M") if d.ngay_dat else "",
                d.ngay_xuat.strftime("%d/%m/%Y %H:%M") if d.ngay_xuat else "",
                d.nguoi_xuat.ho_ten if d.nguoi_xuat else "",
                d.nguoi_nhan,
                d.sdt_nguoi_nhan,
                float(d.tong_tien),
            ]
        )

    # Sheet 3: Lịch sử Phiếu nhập kho
    ws3 = wb.create_sheet(title="Lich_Su_Phieu_Nhap")
    ws3.append(["Mã phiếu", "Ngày nhập", "Nhà cung cấp", "SĐT NCC", "Người lập", "Tổng tiền nhập (VNĐ)", "Ghi chú"])
    for cell in ws3[1]:
        cell.fill = header_fill
        cell.font = header_font

    q_pn = PhieuNhap.query
    if dt_tu:
        q_pn = q_pn.filter(PhieuNhap.ngay_nhap >= dt_tu)
    if dt_den:
        q_pn = q_pn.filter(PhieuNhap.ngay_nhap <= dt_den)
    for pn in q_pn.order_by(PhieuNhap.ma_phieu_nhap.desc()).all():
        ws3.append(
            [
                f"PN{pn.ma_phieu_nhap}",
                pn.ngay_nhap.strftime("%d/%m/%Y %H:%M") if pn.ngay_nhap else "",
                pn.ten_nha_cung_cap,
                pn.sdt_nha_cung_cap or "",
                pn.nguoi_lap.ho_ten if pn.nguoi_lap else "",
                float(pn.tong_tien),
                pn.ghi_chu or "",
            ]
        )

    for ws in (ws1, ws2, ws3):
        for col in ws.columns:
            max_len = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 4, 12), 46)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    ten_file = f"IoTShop_BaoCao_NXT_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    return send_file(
        buf,
        as_attachment=True,
        download_name=ten_file,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
