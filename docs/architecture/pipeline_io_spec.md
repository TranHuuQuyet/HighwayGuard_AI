# Đặc tả Input/Output Pipeline — HighwayGuard AI

Tài liệu này mô tả luồng dữ liệu theo hợp đồng thật trong `src/core/` và tổng hợp câu trả lời kỹ thuật cho phần demo/vấn đáp Slides 15–18. Các số liệu KITTI và dashcam được đối chiếu với Chương 4 của báo cáo.

## Phần 1 — Bảng đặc tả Input/Output 5 khối Pipeline

### Luồng tổng quát

```mermaid
flowchart LR
    V[VideoReader: frame BGR đã resize] --> D[YOLO11s phát hiện]
    D --> T[BoT-SORT + GMC/CMC]
    T --> R[Trapezoid ROI + 3 vùng]
    R --> P[Pinhole HEIGHT]
    P --> K[Kalman 1D theo track_id]
    K --> A[v_rel, TTC, luật OR + Debounce]
    A --> O[Overlay viền/banner]
    A --> B[AudioCue + PCM/WAV]
    A --> E[AlertEvent tùy điều kiện Cooldown]
```

Đầu vào chung là frame BGR đã được `VideoReader` chuẩn hóa về `target_width × target_height` (mặc định `1280 × 720`), cùng `frame_index` và `timestamp_sec`. Pipeline chạy lần lượt qua `HighwayPipeline.process_frame()`.

| Khối | Input | Xử lý / tham số thật | Output và nơi nhận |
|---|---|---|---|
| **1. Phát hiện xe** — [`detector.py`](../../src/core/detector.py), [`config.py`](../../src/core/config.py) | Frame BGR; model mặc định `yolo11s.pt`. | Gọi Ultralytics với `imgsz=640`, `conf=0.35`, `iou=0.45`; chỉ giữ class COCO `2 car`, `3 motorcycle`, `5 bus`, `7 truck`. Hộp lỗi/NaN, kích thước không hợp lệ và bbox ngoài ảnh được loại hoặc clamp. | Các trường bbox `xyxy`, class và confidence được kiểm tra, chuyển sang miền dữ liệu `TrackedVehicle`. API thực tế dùng `model.track()` nên kết quả đã đi cùng tracker ID; mã nguồn không phát hành object detection trung gian riêng. |
| **2. Theo dõi đa đối tượng** — phần tracking trong [`detector.py`](../../src/core/detector.py) | Frame và trạng thái tracker trước đó; detection từ cùng lời gọi `model.track()`. | `tracker="botsort.yaml"`, `persist=True`; tracker YAML mặc định trong bản Ultralytics đang cài đặt cấu hình `gmc_method: sparseOptFlow` cho bù chuyển động camera (GMC/CMC), `track_buffer=30`, ReID tắt. Repo truyền tên YAML, không vendor bản YAML này. `reset()` gọi reset trên từng tracker khi bắt đầu phiên/video mới. | Danh sách `TrackedVehicle(track_id, vehicle_class, confidence, bbox, ...)`. `track_id` được giữ qua frame để ROI, bộ lọc khoảng cách và cảnh báo quản lý trạng thái theo từng xe. |
| **3. Lọc làn và phân bố** — [`roi.py`](../../src/core/roi.py), cấu hình tại [`config.py`](../../src/core/config.py) | Danh sách `TrackedVehicle` có bbox và ID, kích thước frame. | ROI hình thang chuẩn hóa mặc định `((0.15,0.95),(0.42,0.58),(0.58,0.58),(0.85,0.95))`; kiểm tra điểm neo `BOTTOM_CENTER`. Chọn xe dẫn đầu trong ROI theo `bbox.y2` lớn nhất, rồi `bbox.height` để phân định hòa. Đếm vùng ngang theo `region_split_ratios=(0.33,0.67)`. | `(vehicles_with_roi_flags, lead_vehicle | None, ZoneDensity(left, center, right))`. Mật độ đếm xe hợp lệ nhìn thấy trên frame; lựa chọn xe dẫn đầu chỉ xét xe có bottom-center trong ROI. |
| **4. Ước lượng cự ly và khử nhiễu** — [`distance.py`](../../src/core/distance.py), [`smoothing.py`](../../src/core/smoothing.py), [`config.py`](../../src/core/config.py) | Xe dẫn đầu/xe trong ROI, bbox pixel, kích thước frame, `timestamp_sec`, `frame_index`. | Pinhole mặc định `HEIGHT`, FOV `70°`; tiêu cự pixel lấy từ `fov_deg` nếu không cấu hình tường minh. Công thức `d_raw = H_ref × f_px / h_px`; kích thước tham chiếu lấy theo lớp xe. Khoảng cách giới hạn `[0.5,200] m`; bbox extent `<1 px` trả `None`. Kalman hằng vận tốc 1D chạy riêng theo `track_id`; mặc định `smoother_mode=kalman`, trạng thái track bị loại sau hơn 30 frame vắng. Có thể cấu hình EMA (`alpha=0.35`). | Khoảng cách thô, khoảng cách đã làm mượt và vận tốc tiếp cận do smoother ước lượng; Pipeline gắn khoảng cách vào `TrackedVehicle.distance_m` rồi chuyển các giá trị cho khối động học/cảnh báo. |
| **5. Động học, cảnh báo thị giác và âm thanh** — [`alerts.py`](../../src/core/alerts.py), [`visualizer.py`](../../src/core/visualizer.py), [`audio.py`](../../src/core/audio.py) | Xe dẫn đầu, khoảng cách thô/lọc, velocity từ smoother, thời gian/frame index. | `CollisionAlertEngine` tính `v_rel` trên cửa sổ 5 mẫu; chỉ tạo TTC khi `v_rel > 0.5 m/s`. Luật OR: WARNING nếu `d<25 m` **hoặc** `TTC<4 s`; DANGER nếu `d<12 m` **hoặc** `TTC<2.2 s`. Nâng mức cần 3 frame liên tiếp; hạ mức ngay. Cooldown 4 s theo `track_id` áp dụng cho event/snapshot, không trì hoãn overlay trực tiếp; tăng mức nghiêm trọng vẫn phát event ngay. Overlay vẽ viền/banner. `AudioCueScheduler` phát cue theo mức rủi ro; mặc định beep WARNING 880 Hz lặp 2,5 s, DANGER 1320 Hz lặp 1,2 s, PCM int16 22.050 Hz, volume 0,65; có thể tổng hợp WAV và mux vào MP4 qua ffmpeg. | `LeadKinematics(track_id, raw_distance_m, smoothed_distance_m, relative_velocity_mps, ttc_sec, alert_level)` và `AlertEvent | None`; frame đã annotate; cue PCM/WAV tùy cấu hình. Tài liệu task gọi âm thanh bíp là **SPEC-007**, nhưng mã nguồn hiện có không gắn chuỗi ID đó; phần triển khai PCM/WAV nằm trong `audio.py`. |

### Hợp đồng kết quả của một frame

`HighwayPipeline.process_frame(frame_bgr, frame_index, timestamp_sec)` nhận frame BGR và trả về `FrameAnalysisResult` gồm `vehicles`, `lead_vehicle`, `density`, `lead_kinematics`, `alert_event`, `frame_index`, `timestamp_sec`, kích thước frame, `inference_ms` và `fps`. `annotate_frame(frame_bgr, result)` trả riêng frame BGR đã vẽ. Tên trường miền dữ liệu được định nghĩa trong [`models.py`](../../src/core/models.py); điều phối các khối nằm trong [`pipeline.py`](../../src/core/pipeline.py).

> **Ghi chú về ranh giới detector/tracker:** Hai khối đầu được tách để trình bày pipeline, nhưng code thực tế tích hợp chúng trong `YoloBotSortDetector.detect_and_track()` qua một lần gọi `model.track()`. Không có hàm public riêng trả detection chưa gắn track ID.

## Phần 2 — Câu hỏi kỹ thuật trọng tâm (Slides 15–18)

### 1. Vì sao Pinhole HEIGHT ổn định hơn WIDTH?

Trong mô hình Pinhole, khoảng cách tỉ lệ nghịch với kích thước bbox theo pixel. Chiều rộng quan sát thay đổi mạnh khi xe quay hoặc chạy xiên: bbox có thể thu hẹp/mở rộng do góc yaw và phần hông xe lộ ra. Chiều cao chiếu của xe trong các kịch bản KITTI này ít biến động hơn, nên đầu vào `h_px` ổn định hơn.

Kết quả Oracle KITTI trên 200 mẫu, 527 phương tiện trong dải 5–40 m: HEIGHT MAE **3,05 m**, WIDTH MAE **7,88 m**; HEIGHT giảm MAE khoảng **61,3%** so với WIDTH. Đây là kết quả của tập và cấu hình đánh giá cụ thể, không khẳng định HEIGHT luôn chính xác hơn ở mọi camera/miền dữ liệu. Chương 4 cũng ghi rõ chỉ có 8 truck hợp lệ và chưa có bus/motorcycle hợp lệ trong tập lọc.

### 2. Debounce 3 frame và Cooldown 4 giây giảm báo giả thế nào?

Hai cơ chế xử lý hai việc khác nhau:

- **Debounce** chỉ trì hoãn việc leo thang: raw risk phải vượt mức hiện tại trong 3 frame liên tiếp mới đổi trạng thái. Một spike ngắn dưới 3 frame không làm hệ thống nhảy lên WARNING/DANGER. Khi rủi ro giảm, mức cảnh báo được hạ ngay.
- **Cooldown** chống phát sinh event/snapshot trùng cho cùng `track_id` trong 4 giây. Nó không che hoặc trì hoãn cảnh báo overlay trên frame; khi mức nghiêm trọng tăng, event mới vẫn được ghi ngay.

Trên clip an toàn `demo3`, báo cáo ghi 0 frame DANGER giả trên 308 frame, tức FPR DANGER **0,00%** theo định nghĩa `N_DANGER / N_total`; WARNING không được tính là false positive trong chỉ số này. Clip chỉ khoảng 10 giây, nên đây là kết quả sơ bộ trên clip đó, không phải bảo đảm FPR dài hạn ở mọi điều kiện.

### 3. Vì sao camera đơn bị giới hạn vật lý ở xa?

Với `d = H_ref f_px / h_px`, nếu sai số đo bbox theo pixel `δh` gần như cố định thì xấp xỉ sai số khoảng cách là:

```text
|δd| ≈ (H_ref × f_px / h_px²) × |δh|
     = d² / (H_ref × f_px) × |δh|
```

Do đó, độ nhạy sai số tăng gần theo `d²`: khi xe ở xa, bbox chỉ còn ít pixel; lệch 1–2 pixel chiếm tỉ lệ lớn hơn nhiều so với khi xe gần. Một camera đơn cũng không tự biết kích thước thật, pose/yaw hay thay đổi tiêu cự nếu không có giả định/hiệu chuẩn bổ sung. Dải 5–40 m là **phạm vi thực nghiệm KITTI**, không phải ranh giới vật lý cứng của camera. Trong code, bbox extent dưới 1 pixel bị từ chối và kết quả bị clamp tối đa 200 m; các cơ chế đó tránh đầu ra số học không hợp lệ nhưng không khôi phục thông tin hình học đã mất.

## Nguồn đối chiếu trong repository

- Pipeline và hợp đồng frame: [`src/core/pipeline.py`](../../src/core/pipeline.py), [`src/core/models.py`](../../src/core/models.py)
- Tham số mặc định và ngưỡng: [`src/core/config.py`](../../src/core/config.py)
- Phát hiện/theo dõi: [`src/core/detector.py`](../../src/core/detector.py), YAML tracker của Ultralytics `botsort.yaml`
- Đặc tả/thảo luận thiết kế: [Chương 3](../../report/chapters/ch3_thiet_ke_he_thong.tex)
- Kết quả và giới hạn thực nghiệm: [Chương 4](../../report/chapters/ch4_thuc_nghiem_danh_gia.tex)
