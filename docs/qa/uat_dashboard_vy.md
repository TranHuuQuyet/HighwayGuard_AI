# \[IT-3] UAT giao diện Streamlit Dashboard

* **Người test:** Vy
* **Ngày test:** 02/01/2027
* **Commit được test:** 0f2436b

## 1\. Môi trường

|Thông số|Giá trị|
|-|-|
|OS|Windows|
|Python (`python --version`)|3.11.9|
|Streamlit (`streamlit version`)|1.69.0|
|CPU / GPU / RAM|\| CPU / GPU / RAM \| 12th Gen Intel(R) Core(TM) i5-12500H / NVIDIA GeForce RTX 4050 Laptop GPU, Intel(R) UHD Graphics / 16 GB \||
|Trình duyệt|Microsoft Edge|
|Compute Device chọn trên sidebar|auto (FPS đo được khoảng 4–8)|
|Clip dùng để test|demo.mp4 (12.8 MB)|

## 2\. Kết quả Test Case

|ID|Nội dung|Cách thực hiện|Kết quả mong đợi|PASS/FAIL|Ghi chú|
|-|-|-|-|:-:|-|
|TC-UI-01|Khởi chạy Dashboard|`streamlit run src/app/dashboard.py`|Trang mở, không có lỗi đỏ|PASS|Trang mở được, không lỗi đỏ|
|TC-UI-02|Upload video hợp lệ|Video Source = Upload Video, chọn `.mp4`, bấm **Start Highway Analysis**|Khung hình chạy, các chỉ số cập nhật|PASS|demo.mp4 chạy hết, 1079 khung hình|
|TC-UI-03|File sai định dạng|Kéo thả `.txt` và `.jpg` vào ô upload|Ô upload từ chối file, ứng dụng không crash|PASS|.txt và .jpg bị từ chối, không crash|
|TC-UI-04|3 vùng làn và HUD|Quan sát khung hình và hàng chỉ số|Có `L/C/R`, `FPS`, khoảng cách xe dẫn đầu|PASS|Có FPS, L/C/R, d=4.4m trên snapshot|
|TC-UI-05|Cảnh báo động (SPEC-007)|Bật **Enable Alert Border \& Banner**, chạy đoạn bám đuôi / tạt đầu|`WARNING` viền cam, `DANGER` viền đỏ nhấp nháy, có banner|PASS|Có WARNING (cam) và DANGER (đỏ) kèm banner, viền đỏ nhấp nháy|
|TC-UI-06|Đổi Pinhole Mode|**Distance Method** = Pinhole, chạy với `HEIGHT`, đổi sang `WIDTH`, bấm Start lại|Chạy được ở cả hai chế độ, không treo|PASS|Chế độ width chạy hết 600 khung hình, 2 sự kiện, không treo|
|TC-UI-07|Lịch sử và Snapshot|Chạy xong, mở tab **Alert History \& Export**, chọn đúng Session|Đúng thời điểm, mức cảnh báo, có ảnh chụp|PASS|2 sự kiện: WARNING 9.25 s, DANGER 9.3 s, có snapshot|
|TC-UI-08|Xuất CSV|Tab **Alert History \& Export**, bấm **Download CSV**, mở bằng Excel|Đúng cột, đúng tiếng Việt, không lỗi công thức|FAIL|Mở trực tiếp bằng Excel: toàn bộ dữ liệu dồn vào cột A (lỗi #2)|

## 3\. Ảnh minh chứng

!\[TC01](images/tc01\_khoi\_chay.png)
!\[TC02](images/tc02\_upload\_video.png)
!\[TC03](images/tc03\_file\_sai.png)
!\[TC04](images/tc04\_hud\_3\_lan.png)
!\[TC05](images/tc05\_canh\_bao.png)
!\[TC06](images/tc06\_pinhole\_width.png)
!\[TC07](images/tc07\_lich\_su.png)
!\[TC08](images/tc08\_csv\_excel.png)

## 4\. Lỗi phát hiện

|#|Test Case|Bước tái hiện|Kết quả thực tế|Mức độ|Issue|
|:-:|-|-|-|:-:|-|
|1|TC-UI-05/06|Chạy demo.mp4, Pinhole Mode = width, quan sát quanh mốc 05:44:05 trên video|Xe #5 ngay phía trước cách 7.2 m nhưng banner SAFE, Lead Target: None (dưới ngưỡng DANGER 12 m). Nghi do đáy khung xe nằm sát mép trên ROI|Cao||
|2|TC-UI-08|Bấm Download CSV, mở file trực tiếp bằng Excel|Mọi trường nằm chung cột A. Nghi do Windows dùng dấu phân cách danh sách khác dấu phẩy|Trung bình||

!\[BUG01](images/bug01\_mat\_xe\_dan\_dau.png)

## 5\. Đề xuất cải thiện UI

1. File sai định dạng chỉ hiện biểu tượng lỗi, nên hiển thị rõ thông báo "Chỉ hỗ trợ MP4, AVI, MOV, MKV".
2. Thanh phát âm thanh cảnh báo hiện giữa banner và video làm khung hình bị đẩy xuống, nên ẩn thanh này.
3. File CSV nên mở đúng cột ngay khi nhấp đúp trong Excel (ví dụ xuất thêm bản .xlsx).
4. Cột snapshot\_path trong CSV đang ghi đường dẫn đầy đủ trên máy (lộ tên người dùng), nên dùng đường dẫn tương đối.

