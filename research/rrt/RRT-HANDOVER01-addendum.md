# RRT-HANDOVER01 — bổ sung
11 trạng thái truy hồi từ hồ sơ trước, đối chiếu tên trong engine blob 5ce2f0a081dfb106109c43070ecf7602656e09ab và chart blob 6878ef29dd2328db0231fc3f23065fcf5061c1ca:
1 Bắt đầu gom (bat_dau_gom)
2 Chờ SMA30 (cho_sma30)
3 Tái gom (tai_gom)
4 Gom tích lũy (gom_tich_luy)
5 Cảnh báo sóng lớn (canh_bao_song_lon)
6 Gom thất bại (gom_that_bai)
7 Sóng duy trì (song_duy_tri)
8 Sóng điều chỉnh (song_dieu_chinh)
9 Cảnh báo vùng bán (canh_bao_vung_ban)
10 Xác nhận vùng bán (vung_ban_xac_nhan)
11 Kết thúc sóng (confirmed_wave_end)
Chưa tìm được bản phê duyệt nguyên văn; không tự gán màu. Bảo toàn peak2_warning, continuation_pending, continuation, reentry_note, reentry_end; cờ chỉ tại khởi phát đỉnh 2.
Bộ mua bán hiện hữu (lightweight_chart.py stochasticColorMap): %K thô #f3f5fa, EMA 3 #48da87, EMA 3 lần hai #fce06a, EMA 9 #ff646a, EMA 4 #00e5ff, EMA 8 #ff6ec7, Biên trên #ec91ad, Biên dưới #69aaff. Bộ 1–4 và Mua bán sớm giữ nguyên. Không đồng nhất với bộ dây tín hiệu CV03 riêng. Chưa truy hồi được danh mục, màu, công thức bộ dây CV03 riêng; không tự đặt. QA chưa nghiệm thu đầy đủ. Không thay đổi code, main hoặc deploy.
