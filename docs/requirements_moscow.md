# HighwayGuard AI — Bảng yêu cầu MoSCoW

> **Nguồn đối chiếu:** SRS v1.1.0, Báo cáo Chương 1 — Tổng quan bài toán, Báo cáo Chương 3 — Phân tích và thiết kế hệ thống.

## 1. Quy ước MoSCoW

| Mức | Ý nghĩa |
|---|---|
| **Must have** | Bắt buộc để nguyên mẫu thực hiện mục tiêu FCW cốt lõi. |
| **Should have** | Rất quan trọng, nên có; có thể ưu tiên sau luồng cảnh báo cốt lõi nếu nguồn lực hạn chế. |
| **Could have** | Tính năng bổ sung, thực hiện khi còn thời gian và tài nguyên. |
| **Won't have (this release)** | Không thuộc phạm vi phiên bản/nguyên mẫu hiện tại. |

> MoSCoW là mức độ ưu tiên, không phải trạng thái hoàn thành. Yêu cầu Should/Could vẫn có thể đã được triển khai và kiểm thử.

## 2. Yêu cầu chức năng (FR)

| Mức | Mã SRS | Yêu cầu | Lý do |
|---|---|---|---|
| **Must have** | FR-01 | Nhận video MP4/AVI/MOV/MKV và chuẩn hóa về 1280×720. | Đầu vào của pipeline phân tích. |
| **Must have** | FR-03 | Phát hiện phương tiện bằng YOLO11s. | Cung cấp đối tượng cho bước theo dõi và phân tích nguy cơ. |
| **Must have** | FR-04 | Theo dõi bằng BoT-SORT (CMC), duy trì `track_id`. | Cần định danh ổn định qua các khung hình. |
| **Must have** | FR-05, FR-06 | Trapezoid ROI, chọn xe dẫn đầu và phân vùng/đếm Left–Center–Right. | Giới hạn vùng phân tích và cung cấp thông tin giao thông. |
| **Must have** | FR-07 | Ước lượng khoảng cách Pinhole; HEIGHT là cấu hình mặc định. | Phương pháp đo khoảng cách cơ sở của nguyên mẫu. |
| **Must have** | FR-10 | Tính vận tốc tương đối trên cửa sổ trượt 5 mẫu và TTC. | Dữ liệu đầu vào đánh giá nguy cơ va chạm. |
| **Must have** | FR-11, FR-12 | Phân loại SAFE/WARNING/DANGER, áp dụng logic cảnh báo và Debounce. | Chức năng FCW trung tâm. |
| **Must have** | FR-13 | Hiển thị cảnh báo trực quan bằng viền và banner. | Người xem nhận biết trạng thái nguy hiểm trực tiếp. |
| **Should have** | FR-08 | Làm mượt khoảng cách bằng Kalman 1 chiều; hỗ trợ EMA. | Giảm dao động phép đo và giúp cảnh báo ổn định. |
| **Should have** | FR-14, FR-22 | Tổng hợp âm thanh bíp, hỗ trợ ghép audio vào MP4; dự phòng video im lặng hợp lệ nếu thiếu FFmpeg. | Tăng khả năng nhận biết cảnh báo và bảo đảm xuất video. |
| **Should have** | FR-15, FR-16 | SQLite lưu sự kiện, JPEG snapshot và xuất CSV an toàn. | Hỗ trợ tra cứu và lưu bằng chứng. |
| **Should have** | FR-17, FR-18 | Web Dashboard Streamlit để chạy phân tích và xem lịch sử/KPI. | Thuận tiện trình diễn và tương tác. |
| **Could have** | FR-09 | Ước lượng khoảng cách tùy chọn bằng Depth Anything V2 Metric Outdoor. | Phương pháp bổ sung để so sánh với Pinhole; cần tài nguyên mô hình. |
| **Could have** | FR-19, FR-20, FR-21 | Công cụ đánh giá/benchmark KITTI 3D và Highway Dashcam, xuất báo cáo chỉ số. | Phục vụ kiểm chứng và so sánh phương pháp, không thuộc luồng cảnh báo trực tiếp. |
| **Won't have (this release)** | Ngoài phạm vi SRS | Điều khiển phanh tự động (AEB), đánh lái (LKA), điều khiển hành trình thích ứng (ACC). | Nguyên mẫu chỉ hỗ trợ nhận thức và cảnh báo FCW. |
| **Won't have (this release)** | Ngoài phạm vi SRS | Tích hợp radar/LiDAR, GPS, OBD-II hoặc CAN bus để kết luận vi phạm khoảng cách pháp lý. | Không thuộc phạm vi nguyên mẫu camera đơn; kết luận pháp lý cần tốc độ và cảm biến đo xa phù hợp. |
| **Won't have (this release)** | Ngoài phạm vi SRS | Huấn luyện lại mô hình và triển khai thiết bị FCW thương mại. | SRS xác định dùng mô hình pretrained và mục đích nghiên cứu học phần. |
| **Won't have (this release)** | Ngoài phạm vi SRS | Hệ thống đa người dùng có đăng nhập/xác thực. | Dashboard vận hành cục bộ phục vụ giám sát và trình diễn. |

## 3. Yêu cầu phi chức năng (NFR)

| Mức | Mã SRS | Yêu cầu / tiêu chí | Lý do |
|---|---|---|---|
| **Must have** | NFR-06 | Tương thích Python 3.10–3.11 trên Linux/Windows/macOS; fallback CUDA → MPS → CPU; xử lý an toàn khi thiếu FFmpeg. | Bảo đảm khả năng cài đặt và chạy trong môi trường khác nhau. |
| **Must have** | NFR-07 | Chống Path Traversal và symlink escape; chống CSV Formula Injection; kiểm soát model path/model ID; gọi FFmpeg an toàn và ghi tệp nguyên tử. | Bảo vệ dữ liệu, đường dẫn và tính toàn vẹn đầu ra. |
| **Must have** | NFR-08, NFR-09, NFR-10 | Tuân thủ các yêu cầu cấu hình, độ tin cậy và kiểm thử theo SRS; kiểm thử offline trên CPU. | Bảo đảm khả năng kiểm thử và vận hành theo đặc tả. |
| **Should have** | NFR-01 | Mục tiêu ≥20 FPS ở 1280×720 trên GPU NVIDIA CUDA; chi phí overlay <1 ms/frame. | Đáp ứng mục tiêu trình diễn gần thời gian thực. |
| **Should have** | NFR-02 | Tách biệt `inference_ms` và `avg_fps`. | Đánh giá hiệu năng minh bạch. |
| **Should have** | NFR-03 | MAE khoảng cách trên tập con KITTI trong ngưỡng SRS 2.5–3.5 m; báo cáo Chương 1 dùng ≤3.50 m. | Đo độ tin cậy ước lượng trong phạm vi demo. |
| **Should have** | NFR-04 | Độ ổn định `track_id` xe dẫn đầu ≥90%. | Giảm gián đoạn theo dõi và reset bộ lọc/Debounce. |
| **Should have** | NFR-05 | Tỷ lệ báo động giả DANGER <5% trên video lái xe an toàn. | Hạn chế cảnh báo sai. |

> **Lưu ý:** SRS v1.1.0 là nguồn chuẩn cho nội dung và mã NFR. Cần giữ nguyên tên/mã/ngưỡng khi cập nhật. Mức MoSCoW là ưu tiên dự án, không phải kết luận rằng yêu cầu đã hoàn thành hay chưa.

## 4. Phạm vi vận hành và giới hạn

| Nội dung | Phạm vi | Diễn giải |
|---|---|---|
| Tham chiếu pháp lý | Thông tư 38/2024/TT-BGTVT; khoảng cách an toàn phụ thuộc tốc độ, báo cáo nêu 35 m tại 60 km/h và 55–100 m khi tốc độ trên 60 km/h. | Cơ sở tham chiếu; không tuyên bố nguyên mẫu camera đơn có thể kết luận vi phạm. |
| Nguyên mẫu demo | Tầm gần 5–40 m. | Vùng thiết kế và kiểm chứng chuyên biệt của HighwayGuard AI. |
| Cấp độ tự động hóa | SAE Level 0. | Chỉ cảnh báo người lái; không tự động phanh hoặc điều khiển xe. |
| Điều kiện vận hành | Theo ODD trong SRS. | Không khẳng định hoạt động tin cậy trong mọi điều kiện thời tiết/ánh sáng. |

## 5. Chỉ số đánh giá chính

| Chỉ số | Ngưỡng mục tiêu |
|---|---:|
| MAE khoảng cách trên tập con KITTI 3D | ≤ 3.50 m |
| Tốc độ xử lý video 1280×720 trên GPU CUDA | ≥ 20 FPS |
| Độ ổn định theo dõi xe dẫn đầu | ≥ 90% |
| Tỷ lệ báo động giả DANGER | < 5% |

Các ngưỡng trên là mục tiêu đánh giá; kết quả thực nghiệm phải báo cáo riêng, không nhầm lẫn mục tiêu với kết quả đã đạt.

## 6. Tài liệu tham chiếu

1. SRS v1.1.0
2. Báo cáo Chương 1 — Tổng quan bài toán.
3. Báo cáo Chương 3 — Phân tích và thiết kế hệ thống.


## Thông tin học phần và nhóm

- **Đề tài:** HighwayGuard AI — Hệ thống Giám sát Giao thông & Cảnh báo Va chạm Sớm (FCW) trên Cao tốc.
- **Môn học:** Chuyên đề Hệ thống giao thông thông minh.
- **Lớp:** 012012203808.
- **Giảng viên:** Vũ Đình Long.
- **Nhóm:** Hữu Quyết.
- **GitHub:** https://github.com/TranHuuQuyet/HighwayGuard_AI
- **Jira:** https://huuquyet120406.atlassian.net/jira/software/projects/IT/summary — Project ITSTEAM (IT).

## Thành viên và đầu mối phụ trách

| Thành viên | MSSV | Vai trò|
|---|---|---|
| Trần Hữu Quyết | 066206014296 | Nhóm trưởng; kiến trúc và lõi AI; SRS; review/merge PR. |
| Trần Minh Cường | 079206032259 | Dữ liệu, thực nghiệm và kiến trúc pipeline; IT-1, IT-8. |
| Nguyễn Huy Đức | 074206005025 | Lý thuyết Mục 2.2 và tiểu luận LaTeX; IT-2, IT-6. |
| Nguyễn Lê Bảo Vy | 083306005540 | Slide, sơ đồ pipeline và kiểm thử UI/UAT; IT-3, IT-7. |
| Lê Trần Đăng Khôi | 080206016469 | MoSCoW, kiểm thử CLI và Quiz; IT-4, IT-9. |
