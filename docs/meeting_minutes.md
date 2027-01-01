# BIÊN BẢN HỌP NHÓM — HIGHWAYGUARD AI

**Nhóm:** Hữu Quyết

## 1. Thông tin học phần và cuộc họp

| Nội dung | Thông tin |
|---|---|
| Đề tài | HighwayGuard AI — Hệ thống Giám sát Giao thông & Cảnh báo Va chạm Sớm (FCW) trên Cao tốc |
| Môn học | Chuyên đề Hệ thống giao thông thông minh |
| Lớp | 012012203808 |
| Giảng viên | Vũ Đình Long |
| Ngày họp | 30/12/2026 |
| Thời gian | 20:00 – 22:00 |
| Hình thức/địa điểm | Online |
| Chủ trì | Trần Hữu Quyết — Nhóm trưởng |

## 2. Thành phần tham dự

| STT | Họ và tên | MSSV | Vai trò |
|---:|---|---|---|
| 1 | Trần Hữu Quyết | 066206014296 | Nhóm trưởng / Kiến trúc & Lõi AI |
| 2 | Trần Minh Cường | 079206032259 | Dữ liệu, Thực nghiệm & Kiến trúc Pipeline |
| 3 | Nguyễn Huy Đức | 074206005025 | Lý thuyết Mục 2.2 & Tiểu luận LaTeX |
| 4 | Nguyễn Lê Bảo Vy | 083306005540 | Thiết kế Slide, Sơ đồ Pipeline & Kiểm thử UI (UAT) |
| 5 | Lê Trần Đăng Khôi | 080206016469 | Quản lý yêu cầu (MoSCoW), Kiểm thử CLI & Quiz |

## 3. Nội dung trao đổi và quyết định

### 3.1. Tên và mục tiêu đề tài

Nhóm thống nhất thực hiện **HighwayGuard AI — hệ thống giám sát giao thông và cảnh báo nguy cơ va chạm sớm phía trước (Forward Collision Warning — FCW)** trên video camera hành trình (dashcam).

Hệ thống dùng thị giác máy tính để nhận diện và theo dõi phương tiện, ước lượng khoảng cách/động học xe phía trước, đánh giá mức độ rủi ro và đưa ra cảnh báo hỗ trợ người lái.

### 3.2. Phân biệt phạm vi pháp lý và phạm vi nguyên mẫu

Nhóm thống nhất trình bày rõ hai tầng phạm vi:

1. **Tầng tham chiếu pháp lý:** tham chiếu Thông tư 38/2024/TT-BGTVT và khoảng cách an toàn tương ứng tốc độ. Theo tài liệu báo cáo của nhóm, ví dụ khoảng cách 35 m tại 60 km/h và các mốc 55–100 m ở dải tốc độ cao hơn được dùng để giải thích bối cảnh pháp lý.
2. **Tầng nguyên mẫu demo:** HighwayGuard AI tập trung cảnh báo va chạm sớm ở tầm gần **5–40 m**, là vùng thiết kế và kiểm chứng của nguyên mẫu.

Không diễn giải rằng nguyên mẫu camera đơn tự động kết luận phương tiện vi phạm khoảng cách an toàn pháp lý. Việc kết luận vi phạm cần dữ liệu tốc độ tức thời và phương tiện đo khoảng cách phù hợp.

### 3.3. Cấp độ tự động hóa và giới hạn

- Nguyên mẫu thuộc **SAE Level 0**.
- Hệ thống chỉ cung cấp thông tin/cảnh báo FCW để hỗ trợ nhận thức người lái.
- Không điều khiển phanh tự động (AEB), không đánh lái (LKA), không điều khiển hành trình thích ứng (ACC).
- Không trình bày nguyên mẫu như hệ thống FCW thương mại hoặc thiết bị thay thế trách nhiệm quan sát của người lái.

### 3.4. Phạm vi kỹ thuật chính

Nhóm thống nhất các nhóm chức năng chính của HighwayGuard AI:

- Đọc và chuẩn hóa video đầu vào.
- Nhận diện phương tiện bằng YOLO11s và theo dõi bằng BoT-SORT (CMC).
- Xác định Trapezoid ROI, chọn xe dẫn đầu và phân vùng Left/Center/Right.
- Ước lượng khoảng cách bằng Pinhole; Depth Anything V2 là phương pháp tùy chọn để đối chiếu.
- Làm mượt dữ liệu, tính vận tốc tương đối và TTC.
- Phân loại SAFE/WARNING/DANGER, áp dụng Debounce.
- Hiển thị cảnh báo trực quan, phát âm thanh bíp và hỗ trợ xuất video.
- Lưu lịch sử cảnh báo, snapshot, xuất CSV và cung cấp Dashboard.
- Đánh giá theo các chỉ số MAE, FPS, Lead Stability và False Positive Rate.

### 3.5. Phân công công việc và thuyết trình

| Thành viên | Vai trò chính | Slide | Đầu việc liên quan |
|---|---|---:|---|
| Trần Hữu Quyết | Nhóm trưởng / Kiến trúc & Lõi AI | 1–7 | SRS, kiến trúc/lõi AI, lý thuyết Mục 2.1, review/merge PR |
| Nguyễn Huy Đức | Lý thuyết Mục 2.2 & Tiểu luận LaTeX | 8–11 | IT-2, IT-6; bài toán quan trắc, biên soạn và rà soát tiểu luận |
| Nguyễn Lê Bảo Vy | Thiết kế Slide, Sơ đồ Pipeline & UAT | 12–14 | IT-3, IT-7; cảm biến, case study, pipeline draw.io, UAT Dashboard |
| Trần Minh Cường | Dữ liệu, Thực nghiệm & Kiến trúc Pipeline | 15–18 | IT-1, IT-8; dữ liệu KITTI, benchmark, video demo, đặc tả I/O pipeline |
| Lê Trần Đăng Khôi | MoSCoW, Kiểm thử CLI & Quiz | 19–24 | IT-4, IT-9; MoSCoW, biên bản họp, CLI QA, quiz 22 câu |

**Thứ tự thuyết trình 24 slide:**

| Người trình bày | Slide phụ trách |
|---|---:|
| Trần Hữu Quyết | 1–7 |
| Nguyễn Huy Đức | 8–11 |
| Nguyễn Lê Bảo Vy | 12–14 |
| Trần Minh Cường | 15–18 |
| Lê Trần Đăng Khôi | 19–24 |

Tổng cộng 24 slide. Khôi điều phối 20 câu trắc nghiệm và 2 câu hỏi mở Q&A.

### 3.6. Công việc chung

Cả 5 thành viên có trách nhiệm:

- Cài đặt công cụ Desktop cần thiết trên máy cá nhân: VS Code, Git, Python 3.10+, draw.io Desktop và Freeplane.
- Tham gia họp chốt đề tài, rà soát chéo slide và báo cáo.
- Phối hợp diễn tập thuyết trình.

## 4. Kết luận cuộc họp

1. Thống nhất tên đề tài và mục tiêu FCW của HighwayGuard AI.
2. Thống nhất tách biệt tham chiếu pháp lý 35–100 m (tùy tốc độ) với phạm vi demo 5–40 m.
3. Thống nhất nguyên mẫu SAE Level 0, chỉ cảnh báo và không điều khiển phương tiện.
4. Sử dụng SRS v1.1.0, Báo cáo Chương 1 và Chương 3 làm cơ sở xây dựng bảng yêu cầu MoSCoW.
5. Thống nhất thành phần nhóm, vai trò và phân công 24 slide như Mục 3.5.
6. Các thành viên hoàn thiện đầu việc, rà soát chéo và phối hợp chuẩn bị thuyết trình.

## 5. Theo dõi công việc sau họp

| STT | Công việc | Người phụ trách |
|---:|---|---|---|
| 1 | Hoàn thiện nội dung slide 1–7 | Trần Hữu Quyết |
| 2 | Hoàn thiện nội dung slide 8–11 | Nguyễn Huy Đức |
| 3 | Hoàn thiện nội dung slide 12–14 | Nguyễn Lê Bảo Vy |
| 4 | Hoàn thiện nội dung slide 15–18 | Trần Minh Cường |
| 5 | Hoàn thiện nội dung slide 19–24 và Quiz | Lê Trần Đăng Khôi |
| 6 | Rà soát MoSCoW với SRS và báo cáo | Cả nhóm |
