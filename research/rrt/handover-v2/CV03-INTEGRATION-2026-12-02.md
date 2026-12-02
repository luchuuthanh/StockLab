# StockLab CV03 · tích hợp Engine và biểu đồ riêng

Nền tảng là c3935ff5a25cf293024990527ae19482da6f8a82. Ba tệp Engine, đỉnh 2 và WATCH45 tại commit này khớp P1-A-V02 từng byte. Biểu đồ riêng dùng kết quả Engine gốc, bổ sung lớp ghi chú trình bày. Giữ nguyên mã biểu đồ chính và năm bộ mua bán.

## Theo dõi tồn đọng

| Mục | Phạm vi | Trạng thái |
|---|---|---|
| P4.06 | PVD, cửa sổ N 18/12/2023 | Chuyển sang đối chiếu 14 cửa sổ khác biệt. Chưa sửa công thức. |
| P4.04 | HCM, 16/07/2026 | Giữ sai khác mẫu tham chiếu 111 so với Engine 000 theo hồ sơ đã duyệt. |
| Đợt kiểm định này | VCB | Tạm loại khỏi mẫu kiểm định theo yêu cầu. Mã VCB vẫn thuộc phạm vi phần mềm. |

## Thay đổi theo bàn giao

- BMP có ghi chú “Gom tiếp” trên phiên đạt đầu tiên trong N+1/N+2 thuộc hai mốc BMP đã đối chiếu: N 19/12/2023 và N 31/01/2024. Điều kiện gồm vùng tái gom có sẵn, MACD dương và EMA7 trong ±1% so với SMA30. Ghi chú xuất hiện ngày 20/12/2023 và 01/02/2024. Cửa sổ WATCH45, màu vùng gom và sự kiện Engine giữ nguyên.
- CTG hiển thị ghi chú N+4/N+5/N+6 kể từ xác nhận vượt đỉnh N+4 của Engine trong cùng cửa sổ WATCH45. Đối chiếu hai chuỗi 29/12/2023, 02–03/01/2024 và 20–22/02/2024.
- Bộ lọc và biểu đồ riêng CV03 chia sẻ cùng lịch sử D1, với sáu năm tải nguồn để có khoảng khởi động cho phiên đầu của kỳ xem xét năm năm. Thời lượng thực tế phụ thuộc lịch sử nguồn trả về. Tiêu chí bộ lọc và biểu đồ chính giữ nguyên.
- Biểu đồ riêng có nhãn Replay N+3/N+4 và ghi chú ở phiên đã biết. Bố cục giữ chiều cao vùng nến khi đóng các bảng phụ.

## Bằng chứng và chạy lại

Dữ liệu fixture từ artifact 15351332900, SHA256 `8197fb8d53ec3e7353d7b835935686dd40f3cf835cbdc7c4f55f58995ba9db9a`. Tệp dữ liệu thô ở trong gói bàn giao. Các lệnh sau chạy từ gốc repo với dữ liệu giải nén vào thư mục riêng:

```bash
python research/rrt/handover-v2/verify_chart_integration.py RAW_DIR HANDOVER_DIR/CV03-37-verified-comparison.csv P1_A_DIR/04-TEST PREVIEW_DIR
# Playwright Chromium đã cài hoặc CV03_CHROMIUM trỏ đến executable Chromium.
python research/rrt/handover-v2/verify_chart_browser.py PREVIEW_DIR
python research/rrt/handover-v2/verify_chart_streamlit.py RAW_DIR
```

Xem `chart-integration.log` và `chart-browser.log`. Kiểm thử giao diện dùng Chromium với cấu hình iPhone 13 và Streamlit AppTest cục bộ cấp dữ liệu fixture. Safari trên iPhone thật và máy chủ Streamlit triển khai chưa được kiểm thử. Công việc này dừng tại commit trên nhánh thử nghiệm để chủ nghiệm thu.
