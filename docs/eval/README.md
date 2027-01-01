# Hồ sơ kết quả thực nghiệm

Thư mục này tổng hợp kết quả benchmark định lượng của HighwayGuard AI.

- [KITTI 3D — so sánh Pinhole HEIGHT/WIDTH](kitti_3way_report.md): 200 mẫu, 527 phương tiện, 5–40 m; MAE 3,05 m và 7,88 m.
- [Dashcam GPU](dashcam_report.md): 3 clip, 3.012 khung hình 1280×720, RTX 4060; 34,83 FPS, Lead Track Stability 99,54%, FPR demo3 0,00%.
- [Benchmark CPU fallback](cpu_benchmark_log.md): Intel Core i7-13620H, Python 3.10; 15,83 FPS, 56,44 ms/frame.

## Video demo

Google Drive: [Thư mục video demo HighwayGuard AI](https://drive.google.com/drive/folders/1XFgELMmeIXPkreVTIpJUizA0rFpeZT9d?usp=sharing). Video trình diễn yêu cầu có âm thanh bíp SPEC-007.

## Minh chứng hình ảnh

Ảnh dashboard và tình huống nằm trong [`docs/images/`](../images/). Trước khi commit, cần mở và kiểm tra trực quan từng ảnh bản cuối (WARNING khung 282, DANGER khung 285, SUV tạt đầu, Dashboard) để xác nhận toàn bộ biển số đã được làm mờ. Không đưa video MP4 lớn hơn 20 MB vào Git.

## Ghi chú về nguồn dữ liệu

Các con số trên được chép từ thông tin task và kết quả đã công bố trong README dự án. Nhật ký benchmark CPU gốc chưa có trong repo; metadata cấu hình còn thiếu cần bổ sung từ máy chạy benchmark nếu cần tái lập.
