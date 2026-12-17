import re
from functools import wraps
from urllib.parse import urlparse
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash
from models import DonHang, TaiKhoan, db

tai_khoan_bp = Blueprint("tai_khoan", __name__, url_prefix="/tai-khoan")


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        ma_tk = session.get("ma_tai_khoan")
        if not ma_tk:
            flash("Vui lòng đăng nhập hoặc đăng ký tài khoản để mua hàng.", "warning")
            if request.method == "GET":
                next_url = request.full_path.rstrip("?")
            else:
                next_url = urlparse(request.referrer).path if request.referrer else url_for("san_pham.index")
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = url_for("san_pham.index")
            return redirect(url_for("tai_khoan.dang_nhap", next=next_url))

        tk = db.session.get(TaiKhoan, ma_tk)
        if not tk or not tk.trang_thai:
            session.pop("ma_tai_khoan", None)
            flash("Tài khoản không hợp lệ hoặc đã bị khóa.", "danger")
            return redirect(url_for("tai_khoan.dang_nhap"))
        return f(*args, **kwargs)

    return decorated


@tai_khoan_bp.route("/dang-ky", methods=["GET", "POST"])
def dang_ky():
    if session.get("ma_tai_khoan"):
        return redirect(url_for("san_pham.index"))

    next_url = request.args.get("next") or request.form.get("next") or ""

    if request.method == "POST":
        ho_ten = request.form.get("ho_ten", "").strip()
        email = request.form.get("email", "").strip().lower()
        sdt = request.form.get("sdt", "").strip()
        dia_chi = request.form.get("dia_chi", "").strip()
        mat_khau = request.form.get("mat_khau", "")
        xac_nhan_mk = request.form.get("xac_nhan_mk", "")

        if not ho_ten or len(ho_ten) > 100:
            flash("Họ tên không được để trống (tối đa 100 ký tự).", "danger")
        elif not email or "@" not in email:
            flash("Địa chỉ email không hợp lệ.", "danger")
        elif TaiKhoan.query.filter_by(email=email).first():
            flash("Email này đã được đăng ký, vui lòng dùng email khác.", "danger")
        elif sdt and not re.fullmatch(r"0\d{9}", sdt):
            flash("Số điện thoại phải gồm đúng 10 chữ số và bắt đầu bằng số 0.", "danger")
        elif len(mat_khau) < 6:
            flash("Mật khẩu phải có ít nhất 6 ký tự.", "danger")
        elif mat_khau != xac_nhan_mk:
            flash("Mật khẩu xác nhận không khớp.", "danger")
        else:
            tk_moi = TaiKhoan(
                ho_ten=ho_ten,
                email=email,
                mat_khau_bam=generate_password_hash(mat_khau),
                sdt=sdt or None,
                dia_chi=dia_chi[:255] if dia_chi else None,
                vai_tro="KhachHang",
                trang_thai=True,
            )
            db.session.add(tk_moi)
            db.session.commit()
            session["ma_tai_khoan"] = tk_moi.ma_tai_khoan
            session["vai_tro"] = tk_moi.vai_tro
            flash("Đăng ký tài khoản thành công! Bạn có thể mua hàng ngay.", "success")
            if next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("san_pham.index"))

    return render_template("tai_khoan/dang_ky.html", next_url=next_url)


@tai_khoan_bp.route("/dang-nhap", methods=["GET", "POST"])
def dang_nhap():
    if session.get("ma_tai_khoan"):
        return redirect(url_for("san_pham.index"))

    next_url = request.args.get("next") or request.form.get("next") or ""

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        mat_khau = request.form.get("mat_khau", "")

        tk = TaiKhoan.query.filter_by(email=email).first()
        if not tk or not check_password_hash(tk.mat_khau_bam, mat_khau):
            flash("Email hoặc mật khẩu không chính xác.", "danger")
        elif not tk.trang_thai:
            flash("Tài khoản của bạn đã bị khóa. Vui lòng liên hệ quản trị viên.", "danger")
        else:
            session["ma_tai_khoan"] = tk.ma_tai_khoan
            session["vai_tro"] = tk.vai_tro
            flash(f"Xin chào {tk.ho_ten}!", "success")
            if next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            if tk.vai_tro == "Admin":
                return redirect(url_for("admin.index"))
            return redirect(url_for("san_pham.index"))

    return render_template("tai_khoan/dang_nhap.html", next_url=next_url)


@tai_khoan_bp.route("/dang-xuat", methods=["POST"])
def dang_xuat():
    session.pop("ma_tai_khoan", None)
    session.pop("vai_tro", None)
    flash("Đã đăng xuất khỏi hệ thống.", "info")
    return redirect(url_for("san_pham.trang_chu"))


@tai_khoan_bp.route("/ho-so", methods=["GET", "POST"])
@login_required
def ho_so():
    tk = db.session.get(TaiKhoan, session["ma_tai_khoan"])
    if request.method == "POST":
        ho_ten = request.form.get("ho_ten", "").strip()
        sdt = request.form.get("sdt", "").strip()
        dia_chi = request.form.get("dia_chi", "").strip()
        mk_hien_tai = request.form.get("mk_hien_tai", "")
        mk_moi = request.form.get("mk_moi", "")

        if not ho_ten or len(ho_ten) > 100:
            flash("Họ tên không hợp lệ.", "danger")
            return redirect(url_for("tai_khoan.ho_so"))
        if sdt and not re.fullmatch(r"0\d{9}", sdt):
            flash("Số điện thoại phải gồm 10 chữ số bắt đầu bằng 0.", "danger")
            return redirect(url_for("tai_khoan.ho_so"))

        tk.ho_ten = ho_ten
        tk.sdt = sdt or None
        tk.dia_chi = dia_chi[:255] if dia_chi else None

        if mk_moi:
            if not check_password_hash(tk.mat_khau_bam, mk_hien_tai):
                flash("Mật khẩu hiện tại không đúng.", "danger")
                return redirect(url_for("tai_khoan.ho_so"))
            if len(mk_moi) < 6:
                flash("Mật khẩu mới phải có ít nhất 6 ký tự.", "danger")
                return redirect(url_for("tai_khoan.ho_so"))
            tk.mat_khau_bam = generate_password_hash(mk_moi)

        db.session.commit()
        flash("Đã cập nhật thông tin hồ sơ cá nhân.", "success")
        return redirect(url_for("tai_khoan.ho_so"))

    tong_don = DonHang.query.filter_by(ma_tai_khoan=tk.ma_tai_khoan).count()
    don_da_giao = DonHang.query.filter_by(ma_tai_khoan=tk.ma_tai_khoan, trang_thai="DaGiao").count()
    tong_chi_tieu = (
        db.session.query(func.coalesce(func.sum(DonHang.tong_tien), 0))
        .filter(DonHang.ma_tai_khoan == tk.ma_tai_khoan, DonHang.trang_thai == "DaGiao")
        .scalar()
        or 0
    )

    return render_template(
        "tai_khoan/ho_so.html",
        tk=tk,
        tong_don=tong_don,
        don_da_giao=don_da_giao,
        tong_chi_tieu=tong_chi_tieu,
    )
