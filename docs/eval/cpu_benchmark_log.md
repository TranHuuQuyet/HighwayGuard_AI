# Nhật ký benchmark CPU fallback

## Cấu hình máy và kết quả

| Thuộc tính | Giá trị |
|---|---|
| CPU | Intel Core i7-13620H |
| Python | 3.10 |
| Thiết bị xử lý | CPU (`cpu`) |
| Throughput đo được | **15,83 FPS** |
| Thời gian trung bình ghi trong log | **56,44 ms/frame** |

## Ghi chú

Đây là kết quả fallback CPU được cung cấp cho benchmark dự án. Có một điểm cần đối chiếu với log gốc: `56,44 ms/frame` tương ứng khoảng `17,72 FPS` nếu hai số cùng đo một đại lượng thời gian toàn luồng, trong khi FPS được ghi là `15,83`. Hai số chỉ có thể cùng đúng nếu cách tính khác nhau (ví dụ inference time và end-to-end throughput); chưa có log để xác nhận định nghĩa. Chưa có thông tin về tên/phiên bản hệ điều hành, RAM, phiên bản thư viện, mô hình/trọng số, clip đầu vào, độ phân giải, số khung hình và cờ lệnh chạy; các chi tiết này cần được bổ sung từ log gốc nếu có trước khi dùng làm phép đo tái lập.

## Lệnh và log gốc

Lệnh chạy và log console gốc chưa được cung cấp trong dữ liệu repository hiện có. Hãy dán log nguyên bản vào đây hoặc đính kèm artifact benchmark trước khi phát hành báo cáo cuối cùng.
