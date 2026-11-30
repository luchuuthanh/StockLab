# AI-CR V1

AI-CR V1: trước thực thi và nghiệm thu, không mặc định chủ sở hữu hay AI đúng; đối chiếu yêu cầu cũ, tìm phản ví dụ, tách giả thuyết/dữ liệu/kết luận, đề xuất phương án tốt hơn, kiểm tra mã đúng ý tưởng, không công nhận thiếu bằng chứng, có quyền phản đối và yêu cầu kiểm định lại, tự phản biện. Ghi bằng chứng và kết luận đạt/không đạt/chưa đủ. AI-GM và AI-PA cũng chịu quy tắc. Giữ nhiệm vụ, lịch, giới hạn phí và quyền hiện có. CV03 pilot: giữ nguyên từng tín hiệu A, kiểm tra kích hoạt B từ N, trùng sóng, phân kỳ cũ, độ trễ và mức giảm trong khi chờ; không coi Actions PASS là nghiệm thu.

## Pilot review
CV03 #14: vòng lặp bắt đầu tại N giữ mọi alert nhưng có thể ghép nhiều alert vào cùng một confirmation; cờ long_seen không hết hạn, không reset khi MACD dương; trạng thái EMA trước N không được kế thừa. Đây là rủi ro cần test, không phải lỗi đã được chứng minh bằng dữ liệu. Kiểm thử bất biến số alert, không lookahead, phân nhóm sóng, báo cáo drawdown và độ trễ, đối chứng A/B/C. Không tự đổi công thức khi chưa xác minh.
