# PMP1-20: Khảo sát điều chỉnh giờ công và tính phí (Odoo 19)

## 1. Mục tiêu
- Khảo sát quy trình liên kết Project – Timesheets – Sales – Invoicing (`sale_timesheet`) trên Odoo 19.
- Xác định cơ chế kiểm soát chỉnh sửa giờ công trước và sau khi xuất/vào sổ hóa đơn.

## 2. Kết quả kiểm thử T05
- **Mốc 1 – Hóa đơn nháp (`S00003`):** Khách hàng `Công ty ABC Demo`, số lượng `8,00 Giờ`, đơn giá `200.000,00 ₫`, tổng `1.760.000 ₫` (đã bao gồm 10% GTGT). Bảng chấm công (`S00003 - Phát triển phần mềm - Phát triển phần mềm`, mô tả *Xây dựng chức năng đăng nhập*) vẫn có thể xem/điều chỉnh.
- **Mốc 2 – Hóa đơn đã vào sổ (`INV/2026/00002`):** Sau khi xác nhận vào sổ, số giờ và giá trị giữ nguyên (`8,00 Giờ`, `1.760.000 ₫`). Khi thao tác sửa bảng chấm công đã xuất hóa đơn, hệ thống chặn và hiển thị thông báo: *"Thao tác không hợp lệ — Bạn không thể chỉnh sửa bảng chấm công đã được xuất hóa đơn."*

## 3. Bằng chứng chụp màn hình
- Mốc 1a (Nháp): ![Invoice Draft](./t05-01-invoice-draft.png)
- Mốc 1b (Timesheet trước khi vào sổ): ![Timesheet Before Post](./t05-02-timesheet-before-post.png)
- Mốc 2a (Đã vào sổ): ![Invoice Posted](./t05-03-invoice-posted.png)
- Mốc 2b (Chặn sửa): ![Timesheet Locked](./t05-04-timesheet-locked.png)

## 4. Đề xuất tùy chỉnh
- Giữ khóa cứng bản ghi `account.analytic.line` đã liên kết hóa đơn ở trạng thái *Đã vào sổ*.
- Nếu cần điều chỉnh sau khi vào sổ, áp dụng quy trình lập hóa đơn điều chỉnh / credit note hoặc luồng phê duyệt ngoại lệ thay vì sửa trực tiếp giờ công.