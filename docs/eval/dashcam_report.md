# Báo cáo benchmark dashcam cao tốc trên GPU

## Tóm tắt

| Chỉ số | Kết quả |
|---|---:|
| Số clip | 3 (demo, demo2, demo3 an toàn) |
| Tổng số khung hình | 3.012 |
| Độ phân giải xử lý | 1280 × 720 |
| GPU | NVIDIA RTX 4060 |
| Overall average throughput | **34,83 FPS** |
| Lead Track Stability | **99,54%** |
| FPR clip an toàn demo3 | **0,00%** |

## Kết quả theo clip

| Clip | Loại | Device | Frames | Avg FPS | Inference (ms) | Lead frames | ID switches | Stability | Danger frames | FPR | Min distance (m) | Min TTC (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| demo | Tình huống nguy hiểm | CUDA | 1.500 | 31,98 | 25,54 | 223 | 0 | 100,00% | 165 | — | 2,77 | 0,95 |
| demo2 | Tình huống nguy hiểm | CUDA | 1.204 | 38,40 | 20,62 | 759 | 0 | 100,00% | 254 | — | 2,70 | 2,18 |
| demo3 | Lái xe an toàn | CUDA | 308 | 37,52 | 21,09 | 109 | 5 | 95,41% | 0 | **0,00%** | 12,56 | 0,97 |
| **Tổng / overall** | **3 clip** | **CUDA** | **3.012** | **34,83** | — | **1.091** | **5** | **99,54%** | **419** | **0,00% trên demo3** | — | — |

> Lead Track Stability tổng thể được ghi nhận là 99,54% (5 ID switches trên 1.091 lead frames). FPR 0,00% áp dụng cho clip bình thường demo3, với 0 khung DANGER giả trên 308 khung hình an toàn.

## Thiết lập và cách hiểu

Benchmark gồm hai clip tình huống nguy hiểm (`demo`, `demo2`) và một clip lái xe bình thường (`demo3`). Các kết quả throughput theo clip và số liệu tổng hợp được giữ theo kết quả đã công bố trong README dự án. `Avg FPS` là thông lượng toàn luồng; `Inference (ms)` là thời gian suy luận được ghi riêng, nên không nhất thiết nghịch đảo trực tiếp với FPS.

## Video demo

Thư mục Google Drive chứa video demo: [HighwayGuard AI — video demo](https://drive.google.com/drive/folders/1XFgELMmeIXPkreVTIpJUizA0rFpeZT9d?usp=sharing). Theo yêu cầu dự án, bản demo cần có âm thanh bíp SPEC-007.

## Minh chứng hình ảnh trong repository

- Dashboard: [demo_streamlit_dashboard.jpg](../images/demo_streamlit_dashboard.jpg)
- Cảnh báo DANGER / xe tạt đầu: [demo_danger_cut_in.jpg](../images/demo_danger_cut_in.jpg)
- Cảnh báo WARNING / xe tải tiếp cận: [demo_warning_truck_approach.jpg](../images/demo_warning_truck_approach.jpg)

Cần kiểm tra trực quan từng ảnh bản cuối trước khi commit để xác nhận mọi biển số đã được làm mờ.
