# Thiết kế kỹ thuật — Timer & Start/Stop (MF02 / PMP1-18)

- **Dự án / Add-on đích:** `erp_timesheets_student` (trong `custom_addons/`), phụ thuộc `base`, `hr_timesheet`, `project`
- **Model native:** `account.analytic.line` (đối chiếu các trường kế thừa `ts_start_datetime`, `ts_end_datetime`, `ts_review_state`, `ts_period_id`, `ts_version` theo `PMP1-9`)
- **Môi trường khảo sát:** Odoo 19.0 Community (`Home_Studio`) | **Hạn Sprint 1:** 23/12/2026
- **Người thực hiện:** Phạm Quang Huy (TV2) | **Reviewer:** Hải Nhật

## 1. Khảo sát Timer trên Odoo đang sử dụng
- **Bảng chấm công (`hr_attendance`):** Bản Community hiện tại hiển thị nâng cấp, chưa có sẵn miễn phí đủ luồng cho dự án.
- **Chấm công (`hr_timesheet`):** Có thể kích hoạt nhưng tập trung vào ghi nhận giờ thủ công trên `account.analytic.line`; bản thử không cài được `timesheet_grid` và chưa có sẵn bộ Timer Start/Stop hoàn chỉnh kèm khóa chống trùng, đồng bộ đa tab và tách dòng qua nửa đêm.
- **Lưu ý G0:** Các chính sách làm tròn, quy tắc ca qua 00:00, khóa kỳ, điều chỉnh sau hóa đơn và nguồn dữ liệu AI vẫn đang mở — cần xác nhận trước khi merge code.

## 2. Phân tích yêu cầu MF02
- Ghi nhận thời gian tự động theo nhân viên, dự án, công việc; liên kết lần chạy với dòng giờ nháp.
- Tối đa 1 timer đang chạy (`running`) cho mỗi nhân viên; chặn giờ âm, trái quyền hoặc kỳ đã khóa.
- Đồng bộ trạng thái theo server/DB khi mở nhiều tab; gọi Stop lặp / RPC chỉ tạo 1 bản ghi nhờ khóa idempotency.
- Kiểm tra chồng khoảng thời gian `[a, b)` và `[c, d)` của cùng nhân viên theo UTC/múi giờ nghiệp vụ (`a < d` và `c < b`, bỏ qua chính dòng đang sửa; hai khoảng tiếp giáp được chấp nhận).
- Xử lý mất kết nối tạm thời (phục hồi mốc server, xác nhận trước khi ghi nháp) và ca vượt 00:00 (tách đoạn theo ngày).

## 3. Activity Diagram
```text
[Start Timer]
     |
     v
Kiểm tra quyền & kỳ mở -> Có timer đang chạy?
     |-- Có  --> Chặn / Cảnh báo (không tạo phiên thứ 2)
     |-- Không --> Tạo phiên running (lưu start_dt trên server)
                       |
                       +--> Đồng bộ đa tab / Phục hồi mất mạng (theo DB)
                       |
                  [Stop Timer]
                       |
                       v
              Kiểm tra idempotency / trùng RPC
                       |
                       v
              [Vượt 00:00?] --Có--> Tách đoạn theo ngày
                       |
                       v
              Áp làm tròn G0 & kiểm tra chồng khoảng
                       |
                       v
              Tạo/cập nhật dòng nháp account.analytic.line (ts_*)
```

## 4. Thiết kế model Timer
- **Model đề xuất:** `erp.timesheet.timer` (liên kết 1-1/N-1 tới `account.analytic.line` sau khi dừng).
- **Trường dữ liệu chính:**
  - `user_id` (`Many2one` -> `res.users`, bắt buộc)
  - `company_id` (`Many2one` -> `res.company`, đồng bộ đa công ty)
  - `project_id` (`Many2one` -> `project.project`), `task_id` (`Many2one` -> `project.task`)
  - `start_dt`, `stop_dt` (`Datetime`, lưu UTC)
  - `state` (`Selection`: `running`, `stopped`, `logged`, `cancelled`)
  - `idempotency_key` (`Char`, unique/index chống trùng retry & RPC)
  - `analytic_line_id` (`Many2one` -> `account.analytic.line`, gắn các mốc `ts_start_datetime`, `ts_end_datetime`, `ts_period_id`, `ts_version`)
- **Ràng buộc DB:** Partial unique index trên `(user_id)` với điều kiện `state = 'running'` (tối đa 1 timer chạy đồng thời/người), kết hợp kiểm soát cạnh tranh phía ORM/transaction.

## 5. Giao diện dự kiến
```text
+-------------------------------------------------------------------+
| Timer Bar (Header / Project / Task)                               |
| [Project: ________] [Task: ________]  01:24:10   [Start] [Stop]  |
| Trạng thái: Running (đồng bộ DB) | Cảnh báo: Không trùng ca/kỳ khóa |
+-------------------------------------------------------------------+
| Danh sách phiên Timer (List / Form)                               |
| User | Project | Task | Start (UTC/Local) | Stop | State | Line |
+-------------------------------------------------------------------+
```

## 6. Danh sách Test Case
| Mã TC | Tình huống kiểm thử | Kết quả mong đợi |
| :--- | :--- | :--- |
| TC-01 | Bấm Start khi đã có timer `running` | Bị chặn; không tạo phiên thứ 2; DB giữ 1 bản ghi `running` |
| TC-02 | Mở 2 tab & gọi Stop lặp qua RPC | Đồng bộ trạng thái server; chỉ tạo 1 dòng nháp `account.analytic.line` |
| TC-03 | Timer chạy qua 00:00 & mất kết nối tạm thời | Phục hồi mốc server; tách đoạn đúng ngày; không cộng giờ âm/trùng |
| TC-04 | Hai khoảng thời gian giao nhau vs. tiếp giáp | Giao nhau (`a < d` & `c < b`) bị chặn/cảnh báo; tiếp giáp (`09:00-10:00` & `10:00-11:00`) hợp lệ |
