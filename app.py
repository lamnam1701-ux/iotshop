import os
import secrets
import socket
from urllib.parse import quote_plus
from flask import Flask, abort, redirect, render_template, request, session, url_for
from sqlalchemy import func
from werkzeug.middleware.proxy_fix import ProxyFix
from models import DanhGia, DanhMuc, DonHang, GioHang, SanPham, TaiKhoan, db

try:
    import pyodbc
except ImportError:
    pyodbc = None

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
_CLOUD_BUNDLE = os.path.join(BASE_DIR, "cloud_bundle.zip")
if os.path.exists(_CLOUD_BUNDLE) and not os.path.isdir(os.path.join(BASE_DIR, "routes")):
    import zipfile

    with zipfile.ZipFile(_CLOUD_BUNDLE, "r") as _zf:
        _zf.extractall(BASE_DIR)

INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)

SQL_SERVER = os.environ.get("IOTSHOP_SQL_SERVER", "localhost")
SQL_DATABASE = os.environ.get("IOTSHOP_SQL_DATABASE", "IoTShopDB")
SQL_USER = os.environ.get("IOTSHOP_SQL_USER", "")
SQL_PASSWORD = os.environ.get("IOTSHOP_SQL_PASSWORD", "")
SQL_PORT = os.environ.get("IOTSHOP_SQL_PORT", "1433")


def detect_odbc_driver() -> str:
    """Tự động chọn ODBC Driver SQL Server tốt nhất trên Windows."""
    if pyodbc is None:
        return ""
    preferred = [
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
        "SQL Server",
    ]
    installed = set(pyodbc.drivers())
    for drv in preferred:
        if drv in installed:
            return drv
    return ""


SQL_DRIVER = os.environ.get("IOTSHOP_SQL_DRIVER", detect_odbc_driver())


def build_odbc_conn_str(database: str | None = None) -> str:
    db_name = database or SQL_DATABASE
    parts = [
        f"DRIVER={{{SQL_DRIVER}}}",
        f"SERVER={SQL_SERVER}",
        f"DATABASE={db_name}",
    ]
    if SQL_USER:
        parts.append(f"UID={SQL_USER}")
        parts.append(f"PWD={SQL_PASSWORD}")
    else:
        parts.append("Trusted_Connection=yes")
    if "18" in SQL_DRIVER or "17" in SQL_DRIVER:
        parts.append("TrustServerCertificate=yes")
    return ";".join(parts) + ";"


def ensure_local_sqlserver_database() -> None:
    """Tự tạo IoTShopDB khi chạy với SQL Server cục bộ trên Windows."""
    if pyodbc is None or not SQL_DRIVER:
        return
    if SQL_SERVER.lower() not in ("localhost", ".", "127.0.0.1") and not SQL_SERVER.lower().startswith("localhost\\"):
        return
    conn = pyodbc.connect(build_odbc_conn_str("master"), autocommit=True)
    conn.cursor().execute(
        f"IF DB_ID(N'{SQL_DATABASE}') IS NULL CREATE DATABASE [{SQL_DATABASE}];"
    )
    conn.close()


def resolve_database_uri() -> tuple[str, str]:
    """
    Tự động chọn kết nối CSDL phù hợp cho cả 3 môi trường:
    1. Biến IOTSHOP_DATABASE_URI hoặc DATABASE_URL (Render / Railway / Cloud DB).
    2. SQL Server Online từ xa qua IOTSHOP_SQL_SERVER + IOTSHOP_SQL_USER (dùng pyodbc trên Windows hoặc pymssql trên Linux Cloud).
    3. SQL Server cục bộ (localhost/IoTShopDB) trên Windows qua pyodbc; nếu chạy trên Linux Cloud chưa cấu hình DB ngoài thì tự dùng CSDL cloud nội bộ để web chạy 24/7 ngay lập tức.
    """
    explicit_uri = os.environ.get("IOTSHOP_DATABASE_URI") or os.environ.get("DATABASE_URL")
    if explicit_uri:
        if explicit_uri.startswith("postgres://"):
            explicit_uri = explicit_uri.replace("postgres://", "postgresql://", 1)
        return explicit_uri, "Cloud DATABASE_URL"

    # Trường hợp kết nối tới SQL Server Online (VD: MonsterASP.NET / Azure SQL / Somee)
    if SQL_USER and SQL_PASSWORD and SQL_SERVER.lower() not in ("localhost", ".", "127.0.0.1"):
        if pyodbc is not None and SQL_DRIVER:
            return (
                f"mssql+pyodbc:///?odbc_connect={quote_plus(build_odbc_conn_str())}",
                f"Remote SQL Server ({SQL_SERVER}/{SQL_DATABASE} via pyodbc)",
            )
        user_enc = quote_plus(SQL_USER)
        pwd_enc = quote_plus(SQL_PASSWORD)
        return (
            f"mssql+pymssql://{user_enc}:{pwd_enc}@{SQL_SERVER}:{SQL_PORT}/{SQL_DATABASE}?charset=utf8",
            f"Remote SQL Server ({SQL_SERVER}/{SQL_DATABASE} via pymssql)",
        )

    # Trường hợp chạy trên máy Windows có cài SQL Server (SSMS)
    if pyodbc is not None and SQL_DRIVER and not os.environ.get("RENDER") and not os.environ.get("PYTHONANYWHERE_DOMAIN"):
        ensure_local_sqlserver_database()
        return (
            f"mssql+pyodbc:///?odbc_connect={quote_plus(build_odbc_conn_str())}",
            f"Local SQL Server ({SQL_SERVER}/{SQL_DATABASE} - {SQL_DRIVER})",
        )

    # Dự phòng tự động trên Linux Cloud khi chưa gắn biến SQL Server từ xa
    cloud_db_path = os.path.join(INSTANCE_DIR, "iotshop_cloud.db")
    return f"sqlite:///{cloud_db_path}", "Built-in Cloud DB (24/7 Auto-Seeded)"


TRANG_THAI_DON = {
    "ChoXacNhan": ("Chờ xác nhận", "warning text-dark"),
    "DangGiao": ("Đang giao hàng", "primary"),
    "DaGiao": ("Đã giao", "success"),
    "DaHuy": ("Đã hủy", "danger"),
}


def get_lan_ip() -> str:
    """Lấy địa chỉ IPv4 mạng LAN/Wi-Fi để điện thoại và máy khác truy cập vào cửa hàng."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def create_app(database_uri: str | None = None) -> Flask:
    if database_uri:
        resolved_uri, db_label = database_uri, "Custom URI"
    else:
        resolved_uri, db_label = resolve_database_uri()

    app = Flask(__name__, instance_path=INSTANCE_DIR)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config["SECRET_KEY"] = os.environ.get("IOTSHOP_SECRET_KEY", "iotshop-python-sqlserver-2026-secret")
    app.config["SQLALCHEMY_DATABASE_URI"] = resolved_uri
    app.config["IOTSHOP_DB_LABEL"] = db_label
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
    app.config["UPLOAD_FOLDER"] = os.path.join(BASE_DIR, "static", "images", "products")
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB
    app.config["ALLOWED_EXTENSIONS"] = {"png", "jpg", "jpeg", "webp", "svg"}
    app.config["CSRF_ENABLED"] = True

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_app(app)

    from routes.san_pham import san_pham_bp
    from routes.tai_khoan import tai_khoan_bp
    from routes.gio_hang import gio_hang_bp
    from routes.don_hang import don_hang_bp
    from routes.admin import admin_bp

    app.register_blueprint(san_pham_bp)
    app.register_blueprint(tai_khoan_bp)
    app.register_blueprint(gio_hang_bp)
    app.register_blueprint(don_hang_bp)
    app.register_blueprint(admin_bp)

    @app.route("/SanPham")
    def legacy_san_pham():
        return redirect(url_for("san_pham.index"))

    @app.route("/GioHang")
    def legacy_gio_hang():
        return redirect(url_for("gio_hang.index"))

    @app.route("/Admin")
    def legacy_admin():
        return redirect(url_for("admin.index"))

    def generate_csrf_token() -> str:
        if "_csrf_token" not in session:
            session["_csrf_token"] = secrets.token_hex(16)
        return session["_csrf_token"]

    app.jinja_env.globals["csrf_token"] = generate_csrf_token

    @app.before_request
    def verify_csrf():
        if app.config.get("CSRF_ENABLED", True) and request.method == "POST":
            token_session = session.get("_csrf_token")
            token_form = request.form.get("_csrf_token")
            if not token_session or token_session != token_form:
                abort(400)

    @app.after_request
    def track_visitor_activity(response):
        if response.status_code < 400:
            from routes.activity_tracker import record_customer_activity

            record_customer_activity()
        return response

    @app.template_filter("vnd")
    def format_vnd(value) -> str:
        try:
            num = int(round(float(value or 0)))
            return f"{num:,}".replace(",", ".") + " ₫"
        except (ValueError, TypeError):
            return "0 ₫"

    @app.template_filter("dt")
    def format_datetime(value) -> str:
        if not value:
            return "—"
        if hasattr(value, "strftime"):
            return value.strftime("%d/%m/%Y %H:%M")
        return str(value)

    @app.template_filter("ten_trang_thai")
    def ten_trang_thai(code: str) -> str:
        return TRANG_THAI_DON.get(code, (code, "secondary"))[0]

    @app.template_filter("mau_trang_thai")
    def mau_trang_thai(code: str) -> str:
        return TRANG_THAI_DON.get(code, (code, "secondary"))[1]

    @app.context_processor
    def inject_globals():
        current_user = None
        ma_tk = session.get("ma_tai_khoan")
        if ma_tk:
            tk = db.session.get(TaiKhoan, ma_tk)
            if tk and tk.trang_thai:
                current_user = tk
            else:
                session.pop("ma_tai_khoan", None)

        cart_count = 0
        admin_pending_orders = 0
        admin_low_stock_count = 0
        admin_active_carts = 0
        admin_unreplied_reviews = 0

        if current_user:
            cart_count = (
                db.session.query(func.coalesce(func.sum(GioHang.so_luong), 0))
                .filter(GioHang.ma_tai_khoan == current_user.ma_tai_khoan)
                .scalar()
                or 0
            )
            if current_user.vai_tro == "Admin":
                admin_pending_orders = DonHang.query.filter_by(trang_thai="ChoXacNhan").count()
                admin_low_stock_count = SanPham.query.filter(SanPham.so_luong_ton <= 10).count()
                admin_active_carts = (
                    db.session.query(func.count(func.distinct(GioHang.ma_tai_khoan))).scalar() or 0
                )
                admin_unreplied_reviews = (
                    DanhGia.query.filter(DanhGia.phan_hoi_admin.is_(None)).count()
                )

        nav_danh_mucs = (
            DanhMuc.query.filter_by(trang_thai=True).order_by(DanhMuc.ma_danh_muc.asc()).all()
        )
        return {
            "current_user": current_user,
            "cart_count": int(cart_count),
            "nav_danh_mucs": nav_danh_mucs,
            "admin_pending_orders": int(admin_pending_orders),
            "admin_low_stock_count": int(admin_low_stock_count),
            "admin_active_carts": int(admin_active_carts),
            "admin_unreplied_reviews": int(admin_unreplied_reviews),
        }

    @app.errorhandler(400)
    def bad_request(e):
        return (
            render_template(
                "error.html",
                code=400,
                title="Yêu cầu không hợp lệ (HTTP 400)",
                message="Phiên gửi biểu mẫu đã hết hạn hoặc không hợp lệ. Vui lòng quay lại và thử lại.",
            ),
            400,
        )

    @app.errorhandler(403)
    def forbidden(e):
        return (
            render_template(
                "error.html",
                code=403,
                title="Từ chối truy cập (HTTP 403)",
                message="Khu vực này chỉ dành cho Quản trị viên hệ thống.",
            ),
            403,
        )

    @app.errorhandler(404)
    def not_found(e):
        return (
            render_template(
                "error.html",
                code=404,
                title="Không tìm thấy dữ liệu (HTTP 404)",
                message="Trang hoặc đơn hàng bạn yêu cầu không tồn tại.",
            ),
            404,
        )

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        return (
            render_template(
                "error.html",
                code=500,
                title="Lỗi xử lý máy chủ (HTTP 500)",
                message="Đã xảy ra lỗi ngoài ý muốn trong quá trình xử lý. Vui lòng thử lại.",
            ),
            500,
        )

    with app.app_context():
        try:
            db.create_all()
            if not os.environ.get("IOTSHOP_SKIP_AUTOSEED"):
                if TaiKhoan.query.first() is None:
                    from seed import seed_data

                    seed_data(reset=False)
                else:
                    from seed import ensure_schema_extensions

                    ensure_schema_extensions()
        except Exception:
            db.session.rollback()

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    lan_ip = get_lan_ip()

    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        print("=================================================================")
        print(" IoTShop • Python Flask + SQLAlchemy + SQL Server (IoTShopDB)")
        print(f" • Kết nối CSDL hiện tại      : {app.config.get('IOTSHOP_DB_LABEL')}")
        print(f" • Mở trên máy này            : http://127.0.0.1:{port}")
        print(f" • Cùng mạng Wi-Fi / LAN      : http://{lan_ip}:{port}")
        print(" • Hỗ trợ Zalo / Vietcombank  : Zalo 0962515431 | VCB 9962515431")
        print("=================================================================")

    app.run(host="0.0.0.0", port=port, debug=True)
