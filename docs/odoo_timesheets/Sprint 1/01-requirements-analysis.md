# Quản lý giờ công theo dự án

**TV1 · Trưởng nhóm** &nbsp; / &nbsp; Sprint 1 · 7 ngày &nbsp; / &nbsp; Odoo 19 Community

> **Kết quả chính** · Nhân viên thử nghiệm đã ghi được 2 giờ cho một công việc. Add-on của nhóm cài đặt và nâng cấp thành công. Cả hai lần chạy đều đạt 2/2 ca kiểm thử. G0 còn mở vì nhóm chưa xác nhận chính sách và nguồn dữ liệu AI.

## 01 &nbsp; Bài toán và phạm vi

Một nhân viên có thể làm nhiều công việc trong ngày. Quản lý cần biết giờ nào thực sự được ghi nhận, phần nào đã duyệt và phần nào có thể chuyển sang hóa đơn. Nếu chỉ lưu tổng số giờ, hai dòng cùng kéo dài một giờ có thể trùng nhau mà người duyệt không phát hiện được.

Mục tiêu của phân hệ là nối từng dòng giờ với nhân viên, dự án và công việc, giữ được căn cứ khi điều chỉnh và đối chiếu được với phần giờ đã tính phí. Lịch dự kiến của Planning dùng để so sánh. Chấm công sinh trắc học và tính lương nằm ngoài phạm vi mặc định.

## 02 &nbsp; Trách nhiệm và giới hạn truy cập

| Tác nhân | Thao tác cần hỗ trợ | Giới hạn cần kiểm tra |
|---|---|---|
| Nhân viên | Ghi giờ, chạy bộ đếm, xem đề xuất AI và gửi bảng giờ | Chỉ ghi cho mình, với công việc được phép và kỳ còn mở. |
| Quản lý dự án | Duyệt hoặc từ chối từng dòng, ghi lý do | Chỉ xử lý dự án phụ trách và đúng phiên bản đã gửi. |
| Người tổng hợp | Xem, xuất báo cáo và bàn giao phần giờ hợp lệ | Giới hạn theo phạm vi được cấp và công ty. Không tính trùng. |


## 03 &nbsp; Căn cứ khảo sát

Bộ đề ngày 16/12/2026 trong Odoo.zip, thư mục Timesheets gồm REQUIREMENTS.md mục 3–9, 12–14, CUSTOMIZATION.md và EXAMPLES.md. Điều kiện qua G0–G4 theo AI_REQUIREMENTS_STANDARD.md. Kết quả chạy lấy từ database riêng của Sprint 1.

---

# Bảy luồng nghiệp vụ

Mỗi dòng nối yêu cầu chức năng FR, luồng MF và điều kiện nghiệm thu AC cùng số trong tài liệu Timesheets. Cột cuối là tiêu chí cho các sprint phát triển, chưa phải kết quả kiểm thử Sprint 1.

| Luồng · phụ trách | Hiện trạng khảo sát | Phần cần bổ sung và cách nghiệm thu |
|---|---|---|
| 01 ·  Ghi giờ | Đã ghi và đọc lại 2 giờ theo nhân viên, dự án, task. Bản cài có ngày và thời lượng. | Thêm mốc bắt đầu và kết thúc. Chặn giờ âm, task trái quyền và kỳ khóa. Phát hiện khoảng trùng, kể cả khi ghi đồng thời. |
| 02 ·  Bộ đếm | Bản thử không cài được timesheet_grid. Chưa xác nhận timer đáp ứng đề. | Liên kết lần chạy với dòng giờ. Hai tab cùng dừng chỉ tạo một dòng. Thử mất mạng và qua ngày. |
| 03 ·  Nộp và duyệt | Có quyền Timesheets cơ bản. Chưa xác nhận quy trình nộp theo kỳ và duyệt theo dự án. | Chụp dữ liệu và phiên bản lúc nộp. Duyệt hoặc từ chối từng dòng. Chặn sửa hoặc hủy hiệu lực duyệt cũ theo quy định. |
| 04 ·  Điều chỉnh | Mã nguồn sale_timesheet có kiểm soát một số thay đổi sau lập hóa đơn. Chưa cài trên DB này. | Giảm 8 giờ xuống 6 giờ phải ghi chênh lệch −2 giờ, lý do và tham chiếu. Giữ bản gốc, không ghi đè hóa đơn cũ. |
| 05 ·  Bàn giao | Có báo cáo gốc. Mã nguồn sale_timesheet hỗ trợ liên kết đơn bán và hóa đơn. | Lọc giờ đã duyệt đủ điều kiện. Gửi lại cùng yêu cầu không làm tăng giờ tính phí. Lưu phiên bản đơn giá. |
| 06 · Gợi ý task | Có ghi chú và liên kết task. Chưa có mô hình tự huấn luyện. | Xếp hạng tối đa 3 task được phép, kèm nguồn. Đề xuất thiếu căn cứ phải bị từ chối. Chỉ điền nháp sau xác nhận. |
| 07 · Mô tả khách hàng | Dữ liệu nguồn có mô tả công việc. Chưa có mô hình hay tập nhãn được duyệt. | Sinh mô tả gắn nguồn, giữ nguyên giờ và trạng thái. Chặn thông tin nội bộ. Người dùng duyệt trước bàn giao. |

**Quy tắc tích hợp.** Project kiểm tra công việc và quyền tham gia. Employees và Planning cung cấp nhân viên và lịch. Invoicing nhận giờ đủ điều kiện. Mỗi lần bàn giao cần mã yêu cầu, mã hồ sơ và phiên bản để đối soát khi bên nhận không phản hồi.


## 04 &nbsp; Đề xuất cho luồng ghi giờ

Bổ sung ts_start_datetime, ts_end_datetime, ts_review_state, ts_period_id và ts_version bằng cơ chế kế thừa model. Chỉ áp dụng kiểm tra cho dòng Timesheet phù hợp. Tránh làm thay đổi các dòng phân tích kế toán khác. Các trường này chưa nằm trong add-on Sprint 1.

**Quy tắc đề xuất.** Lưu thời điểm theo UTC và hiển thị theo múi giờ nghiệp vụ. Với hai khoảng [a, b) và [c, d) của cùng nhân viên, chúng giao nhau khi a < d và c < b. Bỏ qua chính dòng đang sửa. Hai khoảng tiếp giáp được chấp nhận.

| Ca theo EXAMPLES.md | Dữ liệu | Kết quả cần đạt |
|---|---|---|
| Hai khoảng tiếp giáp | 09:00–10:00 và 10:00–11:00 | Hợp lệ, tổng 2 giờ. |
| Hai khoảng giao nhau | 09:00–10:10 và 10:00–11:00 | Phát hiện 10 phút trùng. Nếu từ chối, tổng cũ phải giữ nguyên. |

**Kiểm soát phía máy chủ.** Kiểm tra cả khi tạo và sửa qua ORM. Khi hai yêu cầu đồng thời cùng ghi cho một nhân viên, cần kiểm soát cạnh tranh trong giao dịch. Khi duyệt phải so phiên bản, ghi người thao tác và lý do. Kiểm thử cả RPC, xuất dữ liệu, tệp đính kèm và tác vụ nền.

---

# Quyết định trước triển khai

**G0 còn mở.** Đã xác minh nền tảng kỹ thuật cho T02. Các quyết định dưới đây cần người phụ trách cung cấp căn cứ và Leader hoặc chủ nhiệm xác nhận trước khi sử dụng làm tiêu chí nghiệm thu.

| Phụ trách | Việc cần quyết định | Bằng chứng cần có |
|---|---|---|
| Hải Nhật và  Phạm Huy | Đơn vị nhỏ nhất, làm tròn, múi giờ, chia ca qua ngày và số timer được chạy cùng lúc. | Ví dụ ca 23:30–00:30, cách tính tổng và xử lý timer chưa dừng. |
| Phạm Huy | Kỳ tuần hay tháng, ai duyệt và khóa, xử lý sửa sau nộp. | Sơ đồ trạng thái, phân quyền theo dự án, ca từ chối và gửi lại. |
| Quốc Trung | Điều kiện tính phí, phiên bản đơn giá và xử lý giảm giờ sau hóa đơn. | Minh chứng thử sale_timesheet và đối soát với Invoicing. |
| Xuân Tân | Nguồn nhãn task đúng, thời điểm cắt lịch sử, quyền sử dụng và chia tập. | Thống kê dữ liệu, quy tắc tạo mẫu âm khó, ca không khớp và người dùng mới. |
| Minh Phát | Nguồn ghi chú, người duyệt mô tả, danh sách thông tin cấm và tiêu chí chấm. | Cặp dữ liệu có nguồn, trường hợp thiếu nguồn, mâu thuẫn và kiểm tra rò rỉ. |

## 05 &nbsp; Điều kiện khả thi của hai bài toán AI

**MF06 · Xếp hạng.** Sàn 500 ngữ cảnh, 2.000 ứng viên, 5.000 cặp có nhãn, 100 ngữ cảnh kiểm thử và ít nhất 30% mẫu âm khó trong các mẫu âm. So với BM25 và công việc gần nhất. Mục tiêu NDCG@5 ≥ 0,65 và Recall@5 ≥ 0,80.

**MF07 · Sinh mô tả.** Sàn 500 cặp đã duyệt có nguồn, 100 đầu vào kiểm thử và ít nhất 20% ca thiếu hoặc mâu thuẫn nguồn. So với mẫu tóm ý và mô hình nền. Các ngưỡng tương ứng là 95% thông tin có căn cứ, 90% cảnh báo đúng và 80% đầu vào trả lời được có kết quả đủ ý.

**Quyết định của Leader đề xuất.** Chưa chuyển sang huấn luyện nếu chưa chứng minh được nguồn hợp lệ, số lượng, phần cứng, phương pháp đánh giá và ngưỡng cải thiện. Mỗi mô hình cần hai thí nghiệm loại bỏ thành phần, phân tích ít nhất 20 lỗi và 30 ca tích hợp. Toàn bộ xử lý AI chạy nội bộ.