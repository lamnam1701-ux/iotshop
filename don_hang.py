from decimal import Decimal
import hashlib
import re
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from models import ChiTietDonHang, DonHang, GioHang, SanPham, TaiKhoan, db
from routes.gio_hang import truy_van_gio_hien_tai
from routes.tai_khoan import login_required

don_hang_bp = Blueprint("don_hang", __name__, url_prefix="/don-hang")


def tinh_ma_kiem_tra_gio(ds_gio: list[GioHang]) -> str:
    """Tạo mã băm trạng thái giỏ hàng + giá bán hiện tại để chống lệch tab và gửi đơn trùng."""
    parts = [
        f"{d.ma_san_pham}:{d.so_luong}:{Decimal(str(d.san_pham.gia_ban)):.2f}"
        for d in sorted(ds_gio, key=lambda x: x.ma_san_pham)
    ]
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def la_chu_don_hang(don: DonHang) -> bool:
    """Chỉ tài khoản đã đặt đơn mới được xem / hủy đơn đó."""
    return don.ma_tai_khoan is not None and don.ma_tai_khoan == session.get("ma_tai_khoan")


@don_hang_bp.route("/dat-hang", methods=["GET"])
@login_required
def dat_hang():
    tk = db.session.get(TaiKhoan, session["ma_tai_khoan"])
    ds_gio = truy_van_gio_hien_tai().order_by(GioHang.ma_gio_hang.asc()).all()

    if not ds_gio:
        flash("Giỏ hàng của bạn đang trống, vui lòng chọn sản phẩm trước khi đặt hàng.", "warning")
        return redirect(url_for("gio_hang.index"))

    tong_tien = Decimal("0")
    for dong in ds_gio:
        sp = dong.san_pham
        if not sp.trang_thai or dong.so_luong > sp.so_luong_ton:
            flash(
                f"Sản phẩm '{sp.ten_san_pham}' hiện chỉ còn {sp.so_luong_ton} {sp.don_vi_tinh}. Vui lòng cập nhật giỏ hàng.",
                "warning",
            )
            return redirect(url_for("gio_hang.index"))
        tong_tien += Decimal(str(sp.gia_ban)) * dong.so_luong

    # Tự điền thông tin nhận hàng từ hồ sơ tài khoản (ưu tiên thông tin vừa nhập nếu form bị lỗi)
    thong_tin_goi_y = session.get("thong_tin_nhan_gan_nhat") or {
        "ho_ten": tk.ho_ten,
        "sdt": tk.sdt or "",
        "dia_chi": tk.dia_chi or "",
    }

    ma_kiem_tra = tinh_ma_kiem_tra_gio(ds_gio)
    return render_template(
        "don_hang/dat_hang.html",
        tk=tk,
        thong_tin_goi_y=thong_tin_goi_y,
        ds_gio=ds_gio,
        tong_tien=tong_tien,
        ma_kiem_tra_gio_hang=ma_kiem_tra,
    )


@don_hang_bp.route("/xac-nhan", methods=["POST"])
@login_required
def xac_nhan_dat_hang():
    ma_tk = session["ma_tai_khoan"]
    nguoi_nhan = request.form.get("nguoi_nhan", "").strip()
    sdt = request.form.get("sdt_nguoi_nhan", "").strip()
    dia_chi = request.form.get("dia_chi_giao", "").strip()
    ghi_chu = request.form.get("ghi_chu", "").strip()
    ma_kiem_tra_form = request.form.get("ma_kiem_tra_gio_hang", "").strip()

    # Lưu tạm vào phiên để khách không mất công nhập lại nếu sửa lỗi
    session["thong_tin_nhan_gan_nhat"] = {
        "ho_ten": nguoi_nhan,
        "sdt": sdt,
        "dia_chi": dia_chi,
    }

    if not nguoi_nhan or len(nguoi_nhan) > 100:
        flash("Vui lòng nhập họ tên người nhận hợp lệ (tối đa 100 ký tự).", "danger")
        return redirect(url_for("don_hang.dat_hang"))

    if not re.fullmatch(r"0\d{9}", sdt):
        flash("Số điện thoại nhận hàng phải gồm đúng 10 chữ số và bắt đầu bằng số 0.", "danger")
        return redirect(url_for("don_hang.dat_hang"))

    if not dia_chi or len(dia_chi) > 255:
        flash("Vui lòng nhập địa chỉ giao hàng (tối đa 255 ký tự).", "danger")
        return redirect(url_for("don_hang.dat_hang"))

    if len(ghi_chu) > 500:
        flash("Ghi chú đơn hàng tối đa 500 ký tự.", "danger")
        return redirect(url_for("don_hang.dat_hang"))

    ds_gio = truy_van_gio_hien_tai().order_by(GioHang.ma_gio_hang.asc()).all()
    if not ds_gio:
        flash("Giỏ hàng đang trống hoặc đơn hàng vừa được gửi thành công.", "warning")
        return redirect(url_for("don_hang.lich_su"))

    ma_kiem_tra_hien_tai = tinh_ma_kiem_tra_gio(ds_gio)
    if ma_kiem_tra_form != ma_kiem_tra_hien_tai:
        flash("Giỏ hàng hoặc giá sản phẩm vừa thay đổi. Vui lòng kiểm tra lại trước khi xác nhận.", "warning")
        return redirect(url_for("don_hang.dat_hang"))

    try:
        tong_tien = Decimal("0")
        don_moi = DonHang(
            ma_tai_khoan=ma_tk,
            nguoi_nhan=nguoi_nhan,
            sdt_nguoi_nhan=sdt,
            dia_chi_giao=dia_chi,
            phuong_thuc_tt="COD",
            trang_thai="ChoXacNhan",
            ghi_chu=ghi_chu or None,
        )
        db.session.add(don_moi)
        db.session.flush()

        for dong in ds_gio:
            sp = db.session.get(SanPham, dong.ma_san_pham)
            if not sp or not sp.trang_thai or dong.so_luong <= 0 or sp.so_luong_ton < dong.so_luong:
                ten_sp = sp.ten_san_pham if sp else f"#{dong.ma_san_pham}"
                raise ValueError(f"Sản phẩm '{ten_sp}' không đủ số lượng tồn kho để đặt hàng.")

            don_gia = Decimal(str(sp.gia_ban))
            thanh_tien = don_gia * dong.so_luong
            tong_tien += thanh_tien

            # Trừ tồn ngay khi đặt hàng thành công
            sp.so_luong_ton -= dong.so_luong
            if sp.so_luong_ton < 0:
                raise ValueError(f"Tồn kho của '{sp.ten_san_pham}' bị âm sau khi đối chiếu.")

            db.session.add(
                ChiTietDonHang(
                    ma_don_hang=don_moi.ma_don_hang,
                    ma_san_pham=sp.ma_san_pham,
                    so_luong=dong.so_luong,
                    don_gia=don_gia,
                    thanh_tien=thanh_tien,
                )
            )
            db.session.delete(dong)

        don_moi.tong_tien = tong_tien
        db.session.commit()
        session.pop("thong_tin_nhan_gan_nhat", None)
        flash(f"Đặt hàng COD thành công! Mã đơn hàng của bạn là #{don_moi.ma_don_hang}.", "success")
        return redirect(url_for("don_hang.thanh_cong", ma_don_hang=don_moi.ma_don_hang))

    except ValueError as err:
        db.session.rollback()
        flash(str(err), "danger")
        return redirect(url_for("gio_hang.index"))


@don_hang_bp.route("/thanh-cong/<int:ma_don_hang>")
@login_required
def thanh_cong(ma_don_hang: int):
    don = db.session.get(DonHang, ma_don_hang)
    if not don or not la_chu_don_hang(don):
        abort(404)
    return render_template("don_hang/thanh_cong.html", don=don)


@don_hang_bp.route("/lich-su")
@login_required
def lich_su():
    trang_thai_loc = request.args.get("trang_thai", "").strip()
    query = DonHang.query.filter_by(ma_tai_khoan=session["ma_tai_khoan"])
    if trang_thai_loc in ("ChoXacNhan", "DangGiao", "DaGiao", "DaHuy"):
        query = query.filter_by(trang_thai=trang_thai_loc)
    ds_don = query.order_by(DonHang.ngay_dat.desc(), DonHang.ma_don_hang.desc()).all()
    return render_template("don_hang/lich_su.html", ds_don=ds_don, trang_thai_loc=trang_thai_loc)


@don_hang_bp.route("/chi-tiet/<int:ma_don_hang>")
@login_required
def chi_tiet(ma_don_hang: int):
    don = db.session.get(DonHang, ma_don_hang)
    if not don or not la_chu_don_hang(don):
        abort(404)
    return render_template("don_hang/chi_tiet.html", don=don)


@don_hang_bp.route("/huy/<int:ma_don_hang>", methods=["POST"])
@login_required
def huy_don(ma_don_hang: int):
    don = db.session.get(DonHang, ma_don_hang)
    if not don or not la_chu_don_hang(don):
        abort(404)

    if don.trang_thai != "ChoXacNhan":
        flash("Chỉ có thể hủy đơn hàng khi đang ở trạng thái 'Chờ xác nhận'.", "warning")
        return redirect(url_for("don_hang.chi_tiet", ma_don_hang=ma_don_hang))

    for ct in don.chi_tiets:
        ct.san_pham.so_luong_ton += ct.so_luong
    don.trang_thai = "DaHuy"
    db.session.commit()

    flash(f"Đã hủy đơn hàng #{don.ma_don_hang} và hoàn lại số lượng tồn kho.", "info")
    return redirect(url_for("don_hang.chi_tiet", ma_don_hang=ma_don_hang))


@don_hang_bp.route("/mua-lai/<int:ma_don_hang>", methods=["POST"])
@login_required
def mua_lai(ma_don_hang: int):
    ma_tk = session["ma_tai_khoan"]
    don = db.session.get(DonHang, ma_don_hang)
    if not don or not la_chu_don_hang(don):
        abort(404)

    da_them = 0
    bo_qua = []
    for ct in don.chi_tiets:
        sp = ct.san_pham
        if not sp or not sp.trang_thai or sp.so_luong_ton <= 0:
            bo_qua.append(sp.ten_san_pham if sp else f"#{ct.ma_san_pham}")
            continue

        dong_gio = GioHang.query.filter_by(ma_tai_khoan=ma_tk, ma_san_pham=sp.ma_san_pham).first()
        sl_hien_tai = dong_gio.so_luong if dong_gio else 0
        sl_moi = min(sl_hien_tai + ct.so_luong, sp.so_luong_ton)

        if sl_moi > sl_hien_tai:
            if dong_gio:
                dong_gio.so_luong = sl_moi
            else:
                db.session.add(GioHang(ma_tai_khoan=ma_tk, ma_san_pham=sp.ma_san_pham, so_luong=sl_moi))
            da_them += 1
        else:
            bo_qua.append(sp.ten_san_pham)

    db.session.commit()
    if da_them > 0:
        msg = f"Đã thêm lại {da_them} linh kiện từ đơn #{don.ma_don_hang} vào giỏ hàng."
        if bo_qua:
            msg += f" (Một số sản phẩm tạm hết/đạt tối đa tồn: {', '.join(bo_qua)})"
        flash(msg, "success")
        return redirect(url_for("gio_hang.index"))

    flash("Các sản phẩm trong đơn này hiện đã hết hàng hoặc đã đạt tối đa tồn kho trong giỏ.", "warning")
    return redirect(url_for("don_hang.chi_tiet", ma_don_hang=ma_don_hang))
