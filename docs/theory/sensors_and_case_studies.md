# Công nghệ cảm biến giao thông và Case Study

> Tài liệu cho task IT-7, đối chiếu Slides 12–14 và Chương 2 báo cáo. Số trong ngoặc vuông trỏ tới mục Tài liệu tham khảo.

## 2.3. Ba nhóm công nghệ cảm biến

Cảm biến là thành phần **dò tìm (Detection)**, một trong bốn thành phần của hệ thống quan trắc ITS (Chương 2 báo cáo). Có thể chia theo vị trí lắp đặt thành ba nhóm.

### 2.3.1. Xâm nhập (In-roadway)

Cảm biến chôn trong hoặc gắn trên mặt đường [1].

| Thiết bị | Nguyên lý | Ứng dụng chính |
| :--- | :--- | :--- |
| Vòng từ cảm ứng | Khối kim loại của xe làm thay đổi độ tự cảm của vòng dây. Chế độ **Pulse** phát một xung mỗi lần xe vào vùng dò (đếm xe); chế độ **Presence** giữ tín hiệu khi xe còn trong vùng dò (đo Occ) | Đếm xe, Occ, tốc độ (vòng đôi), điều khiển đèn tín hiệu |
| Ống hơi nén | Bánh xe đè lên ống tạo xung áp suất | Khảo sát đếm xe, đếm trục tạm thời |
| Áp điện (Piezoelectric) | Vật liệu sinh điện áp khi chịu lực | Đếm trục, phân loại xe, cân động (WIM) |

- **Ưu điểm:** kỹ thuật chín muồi; vòng từ đếm chính xác và không nhạy với mưa, sương, tuyết [1].
- **Nhược điểm:** phải cắt mặt đường khi lắp vòng từ, phải cấm làn khi bảo trì, dây chịu ứng suất do tải xe và nhiệt độ [1]. Ống hơi nén chủ yếu dùng tạm thời và dễ hỏng do xe cộ [2].

### 2.3.2. Không xâm nhập (Over-roadway)

Cảm biến đặt trên giá long môn, cột hoặc bên đường [1].

| Thiết bị | Đo được | Điểm mạnh | Hạn chế |
| :--- | :--- | :--- | :--- |
| Radar CW Doppler | Tốc độ, đếm | Đo tốc độ trực tiếp | Không phát hiện được xe đứng yên [1] |
| Radar FMCW | Đếm, hiện diện, tốc độ, phân loại | Đa làn, ít bị thời tiết ảnh hưởng ở cự ly ngắn [1] | Cần lắp đặt, cấu hình đúng |
| Camera xử lý ảnh (VIP) | Đếm, tốc độ, hiện diện, phân loại | Nhiều làn và vùng dò, dữ liệu phong phú [1] | Bị ảnh hưởng bởi sương, mưa, bóng đổ, bẩn ống kính; ban đêm cần chiếu sáng [1] |
| Hồng ngoại chủ động (laser) | Vị trí, tốc độ, phân loại | Đa làn [1] | Bị ảnh hưởng bởi sương dày, tuyết thổi [1] |
| Hồng ngoại thụ động | Đếm, hiện diện, tốc độ (loại đa vùng) | Gọn, đo được tốc độ với loại đa vùng [1] | Giảm độ nhạy khi mưa lớn, sương dày [1] |
| Siêu âm | Đếm, hiện diện | Phát hiện xe quá khổ [1] | Nhạy với nhiệt độ, nhiễu động không khí [1] |
| Âm thanh thụ động | Đếm, hiện diện, tốc độ | Không bị ảnh hưởng bởi giáng thủy [1] | Giảm chính xác khi trời lạnh, dòng xe dừng–chạy [1] |

### 2.3.3. Tách khỏi đường (Off-roadway)

Dữ liệu lấy từ phương tiện hoặc thiết bị di động, không cần lắp cảm biến trên đoạn đường.

| Công nghệ | Mô tả | Dữ liệu |
| :--- | :--- | :--- |
| GPS / FCD (Floating Car Data) | Xe thăm dò gửi vị trí theo thời gian | Vị trí, tốc độ, thời gian hành trình |
| AVL (Automatic Vehicle Location) | Định vị đội xe (xe buýt, xe tải) | Vị trí, lộ trình |
| AVI (Automatic Vehicle Identification) | Nhận dạng xe qua thẻ hoặc biển số tại các trạm | Thời gian hành trình giữa hai điểm. *AVI vẫn cần đầu đọc bên đường* |
| Dữ liệu mạng di động (Cellular) | Suy ra chuyển động từ thiết bị trong mạng | Tốc độ, thời gian hành trình, xu hướng đi lại |
| Camera hành trình AI (Dashcam) | Xử lý ảnh ngay trên xe | Khoảng cách, tốc độ tiếp cận, TTC quanh xe chủ |

- **Ưu điểm:** phủ rộng, không cần cắt đường.
- **Nhược điểm:** phụ thuộc tỷ lệ xe mẫu và tín hiệu (GPS yếu trong hầm).

### 2.3.4. Bảng so sánh (khớp Slide 13)

| Tiêu chí | Xâm nhập | Không xâm nhập | Tách khỏi đường |
| :--- | :--- | :--- | :--- |
| Thông số đo | q, Occ, tốc độ, chiều dài xe | q, tốc độ, phân loại, hành vi | Vị trí, vận tốc, thời gian hành trình |
| Ưu / nhược | Rất chuẩn; phải cắt mặt đường | Lắp nhanh, đa làn; dễ bị che khuất | Phủ rộng; tùy mật độ xe mẫu |
| Sai số | Thấp (có thể tăng khi xuống cấp) | Trung bình–thấp (tùy góc lắp, ánh sáng) | Phụ thuộc tỷ lệ mẫu và GPS |
| Chi phí | Cao (tính cả cắt đường và bảo trì) | Trung bình–cao (trụ, thiết bị) | Thấp về hạ tầng |
| Thời tiết | Rất tốt | Radar tốt; camera yếu khi đêm, mưa | Ổn định, yếu khi vào hầm |

**Lưu ý về chi phí:** nếu chỉ tính giá mua thiết bị (USD năm 1999, chưa gồm lắp đặt và bảo trì), vòng từ rẻ (500–800), radar vi sóng 700–2.000, camera VIP 5.000–26.000 [1]. Đánh giá "chi phí cao" của vòng từ là tính cả vòng đời (cắt đường, cấm làn, bảo trì).

## 2.4. Case Study thực tế

### 2.4.1. Việt Nam: camera giám sát trên cao tốc

**Pháp Vân – Cầu Giẽ – Cao Bồ – Mai Sơn – QL45 – Nghi Sơn.** Từ ngày 27/8/2026, CSGT xử phạt lỗi không giữ khoảng cách an toàn qua camera giám sát. Camera trên tuyến được bổ sung phần mềm phát hiện lỗi này, và có kế hoạch lắp thêm camera AI [3]. Khoảng cách tối thiểu khi đường khô: 55 m (60–80 km/h), 70 m (80–100 km/h), 100 m (100–120 km/h). Ô tô vi phạm bị phạt 4–6 triệu đồng và trừ 2 điểm giấy phép lái xe [3].

**TP.HCM – Vân Phong.** Toàn tuyến đã lắp camera phạt nguội, các đợt xử lý được báo chí đưa tin tập trung vào lỗi tốc độ [4].

**Nhận xét:** mạnh về hậu kiểm. Người lái không được nhắc ngay trong cabin tại thời điểm đang bám quá gần.

### 2.4.2. Mỹ: PeMS (California)

PeMS (Performance Measurement System) là hệ thống đo hiệu năng đường cao tốc toàn bang California, xử lý dữ liệu vòng từ chu kỳ 30 giây theo thời gian thực, khoảng 2 GB mỗi ngày theo số liệu năm 2001 [5]. Dữ liệu giúp nhà quản lý nắm tình trạng mạng lưới, tìm nút thắt, ước tính thời gian hành trình và hiệu chỉnh mô hình mô phỏng [5].

**Bài học:** hạ tầng cảm biến cố định tạo nền dữ liệu lớn cho điều hành, nhưng không cảnh báo cho từng xe.

### 2.4.3. Quốc tế: Mobileye REM

REM (Road Experience Management) thu dữ liệu ẩn danh từ camera trên các xe thương mại đang lưu thông, tổng hợp trên đám mây thành bản đồ độ phân giải cao (Roadbook) phục vụ lái tự động và hỗ trợ lái [6].

**Bài học:** xe đang chạy có thể đóng vai trò cảm biến di động, không cần thêm hạ tầng đường. Đây là nguồn cảm hứng cho hướng dashcam AI chi phí thấp. REM là công nghệ lập bản đồ, khác chức năng cảnh báo va chạm.

### 2.4.4. Khoảng trống và vị trí của HighwayGuard AI

| Giải pháp | Phạm vi | Cảnh báo trong cabin |
| :--- | :--- | :---: |
| Camera giám sát cao tốc (VN) | Tại vị trí lắp camera | Không |
| PeMS | Tại các trạm cảm biến | Không |
| Mobileye (ADAS) | Quanh xe | Có, giải pháp thương mại đóng |
| HighwayGuard AI | Quanh xe, phía trước cùng làn | Có (hình ảnh và âm thanh), mã nguồn mở |

HighwayGuard AI bổ sung lớp **cảnh báo chủ động**: nhắc người lái trước khi xảy ra vi phạm hoặc va chạm.

**Giới hạn:** đây là nguyên mẫu học thuật, dùng một camera, không can thiệp phanh/lái. Phạm vi trình bày là 5–40 m ban ngày (Slide 15), ngắn hơn khoảng cách tối thiểu 55–100 m trên cao tốc, nên chưa dùng để xác nhận tuân thủ quy định khoảng cách.

## Tài liệu tham khảo

1. FHWA (2006). *Traffic Detector Handbook, 3rd ed., Vol. I*, Chapter 1. FHWA-HRT-06-108. https://www.fhwa.dot.gov/publications/research/operations/its/06108/01.cfm
2. The Vehicle Detector Clearinghouse (2007). *A Summary of Vehicle Detection and Surveillance Technologies used in ITS*. FHWA. https://www.fhwa.dot.gov/policyinformation/pubs/vdstits2007
3. Dân trí (27/8/2026). *Xe không giữ khoảng cách trên cao tốc được phát hiện, xử lý thế nào?* https://dantri.com.vn/thoi-su/xe-khong-giu-khoang-cach-tren-cao-toc-duoc-phat-hien-xu-ly-the-nao-20260827125029650.htm
4. Người Lao Động (2026). *3 ngày, 250 xe khách vi phạm tốc độ trên đường cao tốc TPHCM – Vân Phong*. https://tuoitre.vn/nld/3-ngay-250-xe-khach-vi-pham-toc-do-tren-duong-cao-toc-tphcm-van-phong-196260215053150391.htm
5. Chen, C., Petty, K., Skabardonis, A., Varaiya, P., Jia, Z. (2001). *Freeway Performance Measurement System: Mining Loop Detector Data*. Transportation Research Record 1748. https://its.berkeley.edu/publications/freeway-performance-measurement-system-mining-loop-detector-data
6. Mobileye. *Why and how of making HD maps for automated vehicles*. https://www.mobileye.com/blog/the-why-and-how-of-making-hd-maps-for-automated-vehicles/
