# Báo cáo đánh giá khoảng cách KITTI 3D — Pinhole HEIGHT và WIDTH

## Tóm tắt kết quả

| Chỉ số | Giá trị |
|---|---:|
| Số mẫu KITTI | 200 |
| Số phương tiện hợp lệ | 527 |
| Khoảng cách LiDAR ground truth | 5–40 m |
| Pinhole HEIGHT MAE | **3,05 m** |
| Pinhole WIDTH MAE | **7,88 m** |

Pinhole HEIGHT có MAE thấp hơn Pinhole WIDTH **4,83 m** (giảm khoảng **61,3%** so với WIDTH).

## Phạm vi và phương pháp

Đánh giá trên tập con KITTI 3D Object Detection, dùng khoảng cách LiDAR làm ground truth và so sánh hai cấu hình Pinhole theo chiều cao/chiều rộng bounding box. Chế độ `oracle` sử dụng bounding box ground-truth 2D KITTI, vì vậy kết quả tập trung vào sai số phép ước lượng khoảng cách, không bao gồm sai số phát hiện của YOLO. Các đối tượng ngoài khoảng 5–40 m được loại khỏi phạm vi báo cáo.

Tên file được giữ theo yêu cầu `kitti_3way_report.md`; dữ liệu hiện có trong README chỉ cung cấp kết quả cho HEIGHT và WIDTH. Chưa có số liệu phương pháp thứ ba (Depth Anything V2), nên báo cáo này không tự tạo hoặc suy diễn kết quả đó.

## Kết quả chi tiết hiện có

| Phương pháp | Matched / GT | Recall | MAE (m) | RMSE (m) | Median AE (m) | Bias (m) |
|---|---:|---:|---:|---:|---:|---:|
| Pinhole HEIGHT | 527 / 527 | 100,0% | **3,05** | 3,92 | 2,46 | -2,95 |
| Pinhole WIDTH | 527 / 527 | 100,0% | 7,88 | 9,77 | 6,29 | -7,80 |

### Pinhole HEIGHT theo lớp xe

| Lớp | Số lượng | MAE (m) | RMSE (m) | Median AE (m) | Bias (m) |
|---|---:|---:|---:|---:|---:|
| Car | 519 | 2,99 | 3,82 | 2,44 | -2,91 |
| Truck | 8 | 7,13 | 7,95 | 6,16 | -5,32 |

## Diễn giải

Trong tập mẫu này, Pinhole HEIGHT cho sai số trung bình thấp hơn Pinhole WIDTH và đạt ngưỡng MAE 3,50 m được dùng trong báo cáo dự án. Bias âm cho thấy khoảng cách ước lượng có xu hướng thấp hơn khoảng cách ground truth. Kết quả này chỉ đại diện cho tập KITTI và thiết lập thí nghiệm nêu trên.

## Tái lập

Lệnh tương ứng với đánh giá oracle hai phương pháp được ghi trong README dự án:

```powershell
python -m src.eval.cli kitti --dataset-dir data/kitti/training --mode oracle --max-samples 200
```

Thư mục dữ liệu KITTI và tệp kết quả máy sinh không được đưa vào báo cáo này. Lưu kèm artifact JSON/CSV từ lần chạy benchmark nếu cần kiểm toán từng mẫu.
