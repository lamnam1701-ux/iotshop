-- =============================================================================
-- KỊCH BẢN CƠ SỞ DỮ LIỆU MICROSOFT SQL SERVER: IoTShopDB (8 THỰC THỂ CHUẨN 3NF)
-- Đề tài: Website bán linh kiện IoT kết hợp quản lý Nhập - Xuất - Tồn kho
-- Sinh viên thực hiện: Lâm Minh Nam
-- =============================================================================
IF DB_ID(N'IoTShopDB') IS NULL CREATE DATABASE [IoTShopDB];
GO
USE [IoTShopDB];
GO

CREATE TABLE tai_khoan (
	ma_tai_khoan INTEGER NOT NULL IDENTITY, 
	ho_ten NVARCHAR(100) NOT NULL, 
	email NVARCHAR(120) NOT NULL, 
	mat_khau_bam NVARCHAR(255) NOT NULL, 
	sdt NVARCHAR(15) NULL, 
	dia_chi NVARCHAR(255) NULL, 
	vai_tro NVARCHAR(20) NOT NULL, 
	trang_thai BIT NOT NULL, 
	ngay_tao DATETIME NOT NULL, 
	PRIMARY KEY (ma_tai_khoan), 
	CONSTRAINT ck_taikhoan_vaitro CHECK (vai_tro IN (N'KhachHang', N'Admin')), 
	UNIQUE (email)
);
GO

CREATE TABLE danh_muc (
	ma_danh_muc INTEGER NOT NULL IDENTITY, 
	ten_danh_muc NVARCHAR(100) NOT NULL, 
	mo_ta NVARCHAR(255) NULL, 
	trang_thai BIT NOT NULL, 
	PRIMARY KEY (ma_danh_muc), 
	UNIQUE (ten_danh_muc)
);
GO

CREATE TABLE san_pham (
	ma_san_pham INTEGER NOT NULL IDENTITY, 
	ma_danh_muc INTEGER NOT NULL, 
	ten_san_pham NVARCHAR(150) NOT NULL, 
	mo_ta NVARCHAR(max) NULL, 
	hinh_anh NVARCHAR(255) NULL, 
	gia_ban NUMERIC(18, 2) NOT NULL, 
	don_vi_tinh NVARCHAR(30) NOT NULL, 
	so_luong_ton INTEGER NOT NULL, 
	trang_thai BIT NOT NULL, 
	PRIMARY KEY (ma_san_pham), 
	CONSTRAINT ck_sanpham_giaban CHECK (gia_ban >= 0), 
	CONSTRAINT ck_sanpham_tonkho CHECK (so_luong_ton >= 0), 
	FOREIGN KEY(ma_danh_muc) REFERENCES danh_muc (ma_danh_muc)
);
GO

CREATE TABLE gio_hang (
	ma_gio_hang INTEGER NOT NULL IDENTITY, 
	ma_tai_khoan INTEGER NOT NULL, 
	ma_san_pham INTEGER NOT NULL, 
	so_luong INTEGER NOT NULL, 
	PRIMARY KEY (ma_gio_hang), 
	CONSTRAINT uq_giohang_taikhoan_sanpham UNIQUE (ma_tai_khoan, ma_san_pham), 
	CONSTRAINT ck_giohang_soluong CHECK (so_luong > 0), 
	FOREIGN KEY(ma_tai_khoan) REFERENCES tai_khoan (ma_tai_khoan), 
	FOREIGN KEY(ma_san_pham) REFERENCES san_pham (ma_san_pham)
);
GO

CREATE TABLE don_hang (
	ma_don_hang INTEGER NOT NULL IDENTITY, 
	ma_tai_khoan INTEGER NOT NULL, 
	nguoi_xuat_id INTEGER NULL, 
	ngay_dat DATETIME NOT NULL, 
	ngay_xuat DATETIME NULL, 
	tong_tien NUMERIC(18, 2) NOT NULL, 
	nguoi_nhan NVARCHAR(100) NOT NULL, 
	sdt_nguoi_nhan NVARCHAR(15) NOT NULL, 
	dia_chi_giao NVARCHAR(255) NOT NULL, 
	phuong_thuc_tt NVARCHAR(30) NOT NULL, 
	trang_thai NVARCHAR(30) NOT NULL, 
	ghi_chu NVARCHAR(500) NULL, 
	PRIMARY KEY (ma_don_hang), 
	CONSTRAINT ck_donhang_trangthai CHECK (trang_thai IN (N'ChoXacNhan', N'DangGiao', N'DaGiao', N'DaHuy')), 
	FOREIGN KEY(ma_tai_khoan) REFERENCES tai_khoan (ma_tai_khoan), 
	FOREIGN KEY(nguoi_xuat_id) REFERENCES tai_khoan (ma_tai_khoan)
);
GO

CREATE TABLE chi_tiet_don_hang (
	ma_chi_tiet INTEGER NOT NULL IDENTITY, 
	ma_don_hang INTEGER NOT NULL, 
	ma_san_pham INTEGER NOT NULL, 
	so_luong INTEGER NOT NULL, 
	don_gia NUMERIC(18, 2) NOT NULL, 
	thanh_tien NUMERIC(18, 2) NOT NULL, 
	PRIMARY KEY (ma_chi_tiet), 
	CONSTRAINT ck_ctdh_soluong CHECK (so_luong > 0), 
	CONSTRAINT ck_ctdh_dongia CHECK (don_gia >= 0), 
	FOREIGN KEY(ma_don_hang) REFERENCES don_hang (ma_don_hang), 
	FOREIGN KEY(ma_san_pham) REFERENCES san_pham (ma_san_pham)
);
GO

CREATE TABLE phieu_nhap (
	ma_phieu_nhap INTEGER NOT NULL IDENTITY, 
	ten_nha_cung_cap NVARCHAR(150) NOT NULL, 
	sdt_nha_cung_cap NVARCHAR(15) NULL, 
	dia_chi_ncc NVARCHAR(255) NULL, 
	ma_tai_khoan INTEGER NOT NULL, 
	ngay_nhap DATETIME NOT NULL, 
	tong_tien NUMERIC(18, 2) NOT NULL, 
	ghi_chu NVARCHAR(500) NULL, 
	PRIMARY KEY (ma_phieu_nhap), 
	FOREIGN KEY(ma_tai_khoan) REFERENCES tai_khoan (ma_tai_khoan)
);
GO

CREATE TABLE chi_tiet_phieu_nhap (
	ma_ct_nhap INTEGER NOT NULL IDENTITY, 
	ma_phieu_nhap INTEGER NOT NULL, 
	ma_san_pham INTEGER NOT NULL, 
	so_luong_nhap INTEGER NOT NULL, 
	don_gia_nhap NUMERIC(18, 2) NOT NULL, 
	thanh_tien NUMERIC(18, 2) NOT NULL, 
	PRIMARY KEY (ma_ct_nhap), 
	CONSTRAINT ck_ctpn_soluong CHECK (so_luong_nhap > 0), 
	CONSTRAINT ck_ctpn_dongia CHECK (don_gia_nhap >= 0), 
	FOREIGN KEY(ma_phieu_nhap) REFERENCES phieu_nhap (ma_phieu_nhap), 
	FOREIGN KEY(ma_san_pham) REFERENCES san_pham (ma_san_pham)
);
GO
