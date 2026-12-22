# Môi trường và kết quả chạy

# Cấu hình đã sử dụng

| Thành phần | Kết quả xác minh |
|---|---|
| Máy chủ ứng dụng | Odoo Community 19.0-20261203 trên Docker Desktop |
| Database | PostgreSQL 15.20 · |
| Địa chỉ cục bộ | http://localhost:8069/odoo/timesheets |
| Add-on | erp_timesheets_student · 19.0.1.0.0 · installed |
| Phụ thuộc trực tiếp | base, hr_timesheet, project. Module hr cũng đã được cài. |

Add-on khởi tạo giữ giao diện gốc và bổ sung bộ kiểm thử. Chưa thêm quyền rộng, trường nghiệp vụ hay menu mới. Trên database này, account và sale_timesheet chưa cài. 

---

# Minh chứng trên Odoo

![alt text](my_timesheets.png)

**Hình 1 · My Timesheets.** 

![alt text](APP.png)

**Hình 2 · Apps.** Bỏ bộ lọc Apps rồi tìm ERP Timesheets Student. 



