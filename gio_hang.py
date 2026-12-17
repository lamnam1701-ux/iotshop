from decimal import Decimal
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from models import GioHang, SanPham, db
from routes.tai_khoan import login_required

gio_hang_bp = Blueprint("gio_hang", __name__, url_prefix="/gio-hang")


def truy_van_gio_hien_tai():
    """Giỏ hàng của tài khoản đang đăng nhập (bắt buộc đăng nhập mới được mua)."""
    return GioHang.query.filter_by(ma_tai_khoan=session["ma_tai_khoan"])


def la_chu_dong_gio(dong: GioHang) -> bool:
    return dong.ma_tai_khoan == session.get("ma_tai_khoan")


@gio_hang_bp.route("/")
@login_required
def index():
    ds_dong = truy_van_gio_hien_tai().order_by(GioHang.ma_gio_hang.asc()).all()
    tong_tien = Decimal("0")
    tong_so_luong = 0
    co_loi_ton = False

    for dong in ds_dong:
        if not dong.san_pham.trang_thai or dong.so_luong > dong.san_pham.so_luong_ton:
            co_loi_ton = True
        tong_tien += Decimal(str(dong.san_pham.gia_ban)) * dong.so_luong
        tong_so_luong += dong.so_luong

    return render_template(
        "gio_hang/index.html",
        ds_dong=ds_dong,
        tong_tien=tong_tien,
        tong_so_luong=tong_so_luong,
        co_loi_ton=co_loi_ton,
    )


@gio_hang_bp.route("/them", methods=["POST"])
@login_required
def them():
    ma_tk = session["ma_tai_khoan"]
    ma_sp = request.form.get("ma_san_pham", type=int)
    so_luong_them = request.form.get("so_luong", 1, type=int)
    mua_ngay = request.form.get("mua_ngay") == "1"

    if not ma_sp or not so_luong_them or so_luong_them <= 0:
        flash("Số lượng sản phẩm thêm vào giỏ không hợp lệ.", "danger")
        return redirect(url_for("san_pham.index"))

    sp = db.session.get(SanPham, ma_sp)
    if not sp or not sp.trang_thai:
        flash("Sản phẩm không tồn tại hoặc đã ngừng kinh doanh.", "danger")
        return redirect(url_for("san_pham.index"))

    if sp.so_luong_ton <= 0:
        flash(f"Sản phẩm '{sp.ten_san_pham}' hiện đã hết hàng.", "warning")
        return redirect(request.referrer or url_for("san_pham.index"))

    dong_gio = truy_van_gio_hien_tai().filter_by(ma_san_pham=ma_sp).first()
    sl_moi = (dong_gio.so_luong if dong_gio else 0) + so_luong_them

    if sl_moi > sp.so_luong_ton:
        flash(
            f"Không thể thêm vượt quá số lượng tồn kho ({sp.so_luong_ton} {sp.don_vi_tinh}) của '{sp.ten_san_pham}'.",
            "warning",
        )
        return redirect(request.referrer or url_for("gio_hang.index"))

    if dong_gio:
        dong_gio.so_luong = sl_moi
    else:
        db.session.add(GioHang(ma_tai_khoan=ma_tk, ma_san_pham=ma_sp, so_luong=so_luong_them))

    db.session.commit()
    if mua_ngay:
        return redirect(url_for("don_hang.dat_hang"))
    flash(f"Đã thêm '{sp.ten_san_pham}' vào giỏ hàng.", "success")
    return redirect(url_for("gio_hang.index"))


@gio_hang_bp.route("/cap-nhat", methods=["POST"])
@login_required
def cap_nhat():
    ma_gio_hang = request.form.get("ma_gio_hang", type=int)
    so_luong = request.form.get("so_luong", type=int)

    dong = db.session.get(GioHang, ma_gio_hang) if ma_gio_hang else None
    if not dong or not la_chu_dong_gio(dong):
        abort(404)

    if so_luong is None or so_luong <= 0:
        db.session.delete(dong)
        db.session.commit()
        flash("Đã xóa sản phẩm khỏi giỏ hàng.", "info")
        return redirect(url_for("gio_hang.index"))

    sp = dong.san_pham
    if not sp.trang_thai or so_luong > sp.so_luong_ton:
        flash(
            f"Số lượng yêu cầu vượt quá tồn kho hiện tại ({sp.so_luong_ton} {sp.don_vi_tinh}).",
            "warning",
        )
        return redirect(url_for("gio_hang.index"))

    dong.so_luong = so_luong
    db.session.commit()
    flash("Đã cập nhật số lượng trong giỏ hàng.", "success")
    return redirect(url_for("gio_hang.index"))


@gio_hang_bp.route("/xoa", methods=["POST"])
@login_required
def xoa():
    ma_gio_hang = request.form.get("ma_gio_hang", type=int)

    if ma_gio_hang:
        dong = db.session.get(GioHang, ma_gio_hang)
        if not dong or not la_chu_dong_gio(dong):
            abort(404)
        db.session.delete(dong)
        db.session.commit()
        flash("Đã xóa sản phẩm khỏi giỏ hàng.", "info")
    else:
        truy_van_gio_hien_tai().delete(synchronize_session=False)
        db.session.commit()
        flash("Đã làm trống toàn bộ giỏ hàng.", "info")

    return redirect(url_for("gio_hang.index"))
