# Thiết kế kỹ thuật — Luồng nộp và duyệt theo kỳ (MF03 / PMP1-19)

- **Dự án / Add-on đích:** `erp_timesheets_student` (trong `custom_addons/`)
- **Model native:** `account.analytic.line` (đối chiếu `ts_review_state`, `ts_period_id`, `ts_version` theo `PMP1-9`)
- **Hạn Sprint 1:** 23/12/2026 | **Người thực hiện:** Phạm Quang Huy (TV2) | **Reviewer:** Hải Nhật

## 1. Sơ đồ trạng thái & vòng đời
```text
Draft (Nháp)
  |--[Nộp kỳ + chụp snapshot/version]--> Submitted (Chờ duyệt)
  |                                          |--[Duyệt từng dòng/kỳ]--> Approved (Khóa / Chờ bàn giao)
  |                                          |--[Từ chối + lý do]-----> Rejected (Ghi log) --> Draft
  |                                          +--[Rút lại trước duyệt]--> Draft
  +--[Sửa dòng sau nộp]-----------------> Hủy hiệu lực duyệt cũ hoặc chặn sửa trực tiếp
```

## 2. Phân tích yêu cầu MF03 & quyền theo dự án
- **Nhân viên:** Ghi giờ, chạy bộ đếm, xem theo dự án, xuất AI & gửi bảng giờ; chỉ thao tác trên công việc được phép và kỳ còn mở.
- **Quản lý dự án:** Duyệt hoặc từ chối từng dòng (bắt buộc ghi lý do); chỉ xử lý dự án phụ trách và đúng phiên bản đã gửi.
- **Người tổng hợp:** Xem, xuất báo cáo và bàn giao phần giờ hợp lệ theo phạm vi được cấp và công ty; không tính trùng.
- **Chụp dữ liệu & phiên bản:** Mỗi lần nộp kỳ lưu snapshot bất biến và tăng/kiểm tra `ts_version` để chống ghi đè khi duyệt.

## 3. Chính sách từ chối, sửa sau nộp & điều chỉnh
- **Từ chối:** Bắt buộc nhập lý do, lưu người thao tác/thời điểm/trạng thái trước-sau, trả về `Draft` để sửa và nộp lại.
- **Sửa sau nộp:** Chặn sửa âm thầm trên `account.analytic.line`; nếu sửa bản gốc thì hủy hiệu lực duyệt cũ hoặc yêu cầu rút lại/từ chối.
- **Điều chỉnh sau duyệt / hóa đơn:** Giữ bản gốc, ghi chênh lệch, lý do và tham chiếu (phối hợp `MF04` / `MF05`; không ghi đè hóa đơn cũ).

## 4. Danh sách Test Case
| Mã TC | Tình huống kiểm thử | Kết quả mong đợi |
| :--- | :--- | :--- |
| TC-01 | Nộp kỳ -> Từ chối không nhập lý do | Bị từ chối ở server; giữ nguyên trạng thái và log |
| TC-02 | Sửa entry sau Submit / đã Invoice | Bị chặn sửa trực tiếp; yêu cầu rút lại/từ chối hoặc phiếu điều chỉnh có tham chiếu |
| TC-03 | Duyệt chéo dự án / sai phiên bản (`ts_version`) | Bị từ chối; không đổi `ts_review_state` |
| TC-04 | Phân quyền qua UI, RPC, export, attachment, đa company | Từ chối truy cập trái phạm vi; không dùng `sudo()` bỏ qua ACL |
