from decimal import Decimal
import math
from flask import Blueprint, abort, render_template, request
from sqlalchemy import func, or_
from models import ChiTietDonHang, DanhMuc, DonHang, SanPham, db

san_pham_bp = Blueprint("san_pham", __name__)
PER_PAGE = 8


def _lay_thong_ke_ban_hang() -> dict[int, int]:
    """Trả về dict {ma_san_pham: tong_so_luong_da_ban} tính trên các đơn không bị hủy."""
    rows = (
        db.session.query(
            ChiTietDonHang.ma_san_pham,
            func.coalesce(func.sum(ChiTietDonHang.so_luong), 0),
        )
        .join(DonHang, DonHang.ma_don_hang == ChiTietDonHang.ma_don_hang)
        .filter(DonHang.trang_thai != "DaHuy")
        .group_by(ChiTietDonHang.ma_san_pham)
        .all()
    )
    return {int(ma_sp): int(sl) for ma_sp, sl in rows}


@san_pham_bp.route("/")
def trang_chu():
    danh_mucs = DanhMuc.query.filter_by(trang_thai=True).order_by(DanhMuc.ma_danh_muc.asc()).all()

    dem_sp_rows = (
        db.session.query(SanPham.ma_danh_muc, func.count(SanPham.ma_san_pham))
        .filter(SanPham.trang_thai == True)  # noqa: E712
        .group_by(SanPham.ma_danh_muc)
        .all()
    )
    so_sp_theo_dm = {int(ma_dm): int(cnt) for ma_dm, cnt in dem_sp_rows}

    san_pham_noi_bat = (
        SanPham.query.join(DanhMuc)
        .filter(SanPham.trang_thai == True, DanhMuc.trang_thai == True)  # noqa: E712
        .order_by(SanPham.ma_san_pham.asc())
        .limit(8)
        .all()
    )
    da_ban_map = _lay_thong_ke_ban_hang()
    return render_template(
        "san_pham/trang_chu.html",
        danh_mucs=danh_mucs,
        so_sp_theo_dm=so_sp_theo_dm,
        san_pham_noi_bat=san_pham_noi_bat,
        da_ban_map=da_ban_map,
    )


@san_pham_bp.route("/san-pham")
def index():
    tu_khoa = request.args.get("q", "").strip()
    ma_danh_muc = request.args.get("danh_muc", type=int)
    muc_gia = request.args.get("muc_gia", "").strip()
    chi_con_hang = request.args.get("con_hang") == "1"
    sap_xep = request.args.get("sap_xep", "moi_nhat")
    trang = max(1, request.args.get("trang", 1, type=int))

    query = SanPham.query.join(DanhMuc).filter(
        SanPham.trang_thai == True,  # noqa: E712
        DanhMuc.trang_thai == True,  # noqa: E712
    )

    if tu_khoa:
        like_kw = f"%{tu_khoa}%"
        query = query.filter(
            or_(
                SanPham.ten_san_pham.ilike(like_kw),
                SanPham.mo_ta.ilike(like_kw),
            )
        )

    danh_muc_chon = None
    if ma_danh_muc:
        query = query.filter(SanPham.ma_danh_muc == ma_danh_muc)
        danh_muc_chon = DanhMuc.query.filter_by(ma_danh_muc=ma_danh_muc, trang_thai=True).first()

    if muc_gia == "duoi_50k":
        query = query.filter(SanPham.gia_ban < Decimal("50000"))
    elif muc_gia == "50k_150k":
        query = query.filter(SanPham.gia_ban >= Decimal("50000"), SanPham.gia_ban <= Decimal("150000"))
    elif muc_gia == "tren_150k":
        query = query.filter(SanPham.gia_ban > Decimal("150000"))

    if chi_con_hang:
        query = query.filter(SanPham.so_luong_ton > 0)

    if sap_xep == "ten_az":
        query = query.order_by(SanPham.ten_san_pham.asc())
    elif sap_xep == "ten_za":
        query = query.order_by(SanPham.ten_san_pham.desc())
    elif sap_xep == "gia_tang":
        query = query.order_by(SanPham.gia_ban.asc())
    elif sap_xep == "gia_giam":
        query = query.order_by(SanPham.gia_ban.desc())
    else:
        query = query.order_by(SanPham.ma_san_pham.desc())

    tong_sp = query.count()
    tong_trang = max(1, math.ceil(tong_sp / PER_PAGE))
    if trang > tong_trang:
        trang = tong_trang

    ds_san_pham = query.offset((trang - 1) * PER_PAGE).limit(PER_PAGE).all()
    danh_mucs = DanhMuc.query.filter_by(trang_thai=True).order_by(DanhMuc.ma_danh_muc.asc()).all()
    da_ban_map = _lay_thong_ke_ban_hang()

    return render_template(
        "san_pham/index.html",
        ds_san_pham=ds_san_pham,
        danh_mucs=danh_mucs,
        danh_muc_chon=danh_muc_chon,
        tu_khoa=tu_khoa,
        ma_danh_muc=ma_danh_muc,
        muc_gia=muc_gia,
        chi_con_hang=chi_con_hang,
        sap_xep=sap_xep,
        trang=trang,
        tong_trang=tong_trang,
        tong_sp=tong_sp,
        da_ban_map=da_ban_map,
    )


@san_pham_bp.route("/san-pham/<int:ma_san_pham>")
def chi_tiet(ma_san_pham: int):
    sp = SanPham.query.filter_by(ma_san_pham=ma_san_pham, trang_thai=True).first()
    if not sp or not sp.danh_muc.trang_thai:
        abort(404)

    da_ban = (
        db.session.query(func.coalesce(func.sum(ChiTietDonHang.so_luong), 0))
        .join(DonHang, DonHang.ma_don_hang == ChiTietDonHang.ma_don_hang)
        .filter(ChiTietDonHang.ma_san_pham == sp.ma_san_pham, DonHang.trang_thai != "DaHuy")
        .scalar()
        or 0
    )

    lien_quan = (
        SanPham.query.filter(
            SanPham.ma_danh_muc == sp.ma_danh_muc,
            SanPham.ma_san_pham != sp.ma_san_pham,
            SanPham.trang_thai == True,  # noqa: E712
        )
        .limit(4)
        .all()
    )
    return render_template("san_pham/chi_tiet.html", sp=sp, da_ban=int(da_ban), lien_quan=lien_quan)
