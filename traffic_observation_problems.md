# [IT-6] Lời giải 5 bài toán quan trắc dòng giao thông (Mục 2.2)

## Ký hiệu chung

| Ký hiệu | Ý nghĩa | Đơn vị |
|---|---|---|
| q | Lưu lượng | xe/giờ |
| k | Mật độ | xe/km/làn |
| v, v_s, v_t | Vận tốc từng xe, tốc độ trung bình không gian, tốc độ trung bình thời gian | m/s hoặc km/h |
| Occ | Độ chiếm dụng, từ 0 đến 1 | không thứ nguyên |
| L_v | Chiều dài xe | m |
| L_h | Chiều dài có hiệu của vùng dò (trong báo cáo ký hiệu L_eff) | m |
| on | Thời gian xe chiếm vùng dò | s |

Công thức nền: q = k × v_s. Đổi đơn vị: 1 m/s = 3,6 km/h.

Các số liệu trong ví dụ là số giả định để minh họa cách tính.

---

## Bài toán 1. Ước lượng vận tốc

Có 3 nhóm phương pháp song song: vòng từ kép (trực tiếp, độ chính xác rất cao), vòng từ đơn (gián tiếp, cần giả định chiều dài xe) và nhóm không xâm nhập hoặc di động.

### a) Vòng từ kép

**Công thức:** v = D / Δt, với D là khoảng cách giữa hai vòng (m), Δt là chênh lệch thời điểm kích hoạt (s).

**Điều kiện:** hai vòng đặt gần nhau trên cùng làn, cùng một xe kích hoạt cả hai, vận tốc gần như không đổi giữa hai vòng.

**Ví dụ:** D = 6 m, Δt = 0,24 s.

1. v = 6 / 0,24 = 25 m/s
2. v = 25 × 3,6 = **90 km/h**

### b) Vòng từ đơn

**Công thức:** v_s ≈ q × (L_v + L_h) / Occ

**Điều kiện:** L_v là chiều dài xe trung bình giả định, dòng xe tương đối ổn định và đồng nhất, Occ > 0. Đây là giá trị ước lượng, không phải đo trực tiếp.

**Ví dụ:** q = 1.200 xe/giờ (một làn), L_v = 4,5 m, L_h = 2 m, Occ = 0,10.

1. L_v + L_h = 6,5 m = 0,0065 km
2. v_s ≈ 1.200 × 0,0065 / 0,10 = **78 km/h**

### c) Thiết bị không xâm nhập và di động

- **Radar Doppler:** v = Δf × c / (2 × f0 × cos θ), với Δf là độ dịch tần (Hz), f0 là tần số phát (Hz), c ≈ 3 × 10⁸ m/s, θ là góc giữa tia radar và hướng xe chạy. Ví dụ f0 = 24,15 GHz, Δf = 4.025 Hz, θ ≈ 0° thì v = 25 m/s = 90 km/h.
- **Camera VIP (xử lý ảnh):** đặt hai vạch ảo cách nhau D đã hiệu chuẩn, tính v = D / Δt. Độ chính xác phụ thuộc hiệu chuẩn camera và tốc độ khung hình.
- **GPS (xe thăm dò):** v = quãng đường giữa hai lần định vị / thời gian giữa hai lần đó. Kết quả phụ thuộc sai số định vị và tần suất lấy mẫu.

---

## Bài toán 2. Ước lượng chiều dài xe và lợi ích

**Công thức:** L_v = v × on − L_h

**Điều kiện:** v đo được (ví dụ bằng vòng từ kép), vận tốc không đổi khi xe đi qua vùng dò, đã hiệu chuẩn L_h.

**Ví dụ:** v = 25 m/s, on = 0,26 s, L_h = 2 m.

1. Quãng đường trong thời gian chiếm dụng: 25 × 0,26 = 6,5 m
2. L_v = 6,5 − 2 = **4,5 m**

**Bốn lợi ích trong ITS:**

1. Phân loại xe tự động (xe con, xe tải, xe khách).
2. Quy đổi xe về đơn vị xe con (PCU) và hỗ trợ lập kế hoạch bảo trì đường.
3. Hỗ trợ thu phí ETC và kiểm soát tải. Chiều dài chỉ dùng để phân loại, không thay thế cân tải trọng.
4. Hiệu chỉnh khi tính mật độ k từ Occ: k = Occ / (L_v + L_h).

---

## Bài toán 3. Tính lưu lượng tại giao lộ

**Công thức:** q = N / T, với N là số xe đếm được, T là thời gian quan sát (giờ). Với đợt đếm 15 phút: q = N / 0,25, đơn vị xe/giờ hoặc PCU/giờ (khi N đã quy đổi sang PCU).

**Cách làm:** đếm riêng từng nhánh vào giao lộ và từng hướng rẽ (trái, thẳng, phải).

**Điều kiện:** việc quy đổi 15 phút ra giờ giả định lưu lượng trong cả giờ giữ như trong 15 phút đó.

**Ví dụ:** một nhánh đếm được 300 xe trong 15 phút (T = 0,25 giờ).

| Hướng | Số xe trong 15 phút | q (xe/giờ) |
|---|---|---|
| Rẽ trái | 60 | 240 |
| Đi thẳng | 200 | 800 |
| Rẽ phải | 40 | 160 |
| **Cả nhánh** | **300** | **1.200** |

q = 300 / 0,25 = **1.200 xe/giờ**. Các nhánh còn lại tính tương tự.

**Ứng dụng:** tối ưu pha đèn tín hiệu theo lưu lượng từng nhánh và từng hướng.

---

## Bài toán 4. Ước lượng mật độ từ ảnh hoặc video

### a) Ảnh góc rộng hoặc drone

**Công thức:** k = N / (L × số làn). Khoanh vùng đoạn đường dài L (km) và xác định số làn trên khung hình.

**Điều kiện:** ảnh chụp tại một thời điểm, thấy hết đoạn đường, biết chiều dài thực L.

**Ví dụ:** 45 xe, L = 0,5 km, 3 làn.

k = 45 / (0,5 × 3) = **30 xe/km/làn**

### b) Video từ camera cố định

Camera chỉ thấy đoạn ngắn nên ước lượng gián tiếp, tính cho từng làn.

- **Dùng vùng dò ảo:** Occ = Σ on / T, rồi k = Occ / (L_v + L_h). Ví dụ Occ = 0,195 và L_v + L_h = 0,0065 km thì k = 30 xe/km/làn.
- **Dùng lưu lượng và tốc độ:** k = q / v_s. Ví dụ q = 1.200 xe/giờ/làn và v_s = 40 km/h thì k = 30 xe/km/làn.

---

## Bài toán 5. Bẫy lưu lượng thấp và thời gian hành trình

Lưu lượng q thấp có thể ứng với hai trạng thái trái ngược.

| Trạng thái | q | Occ | v | Thời gian hành trình |
|---|---|---|---|---|
| Đường vắng | thấp | gần 0% | cao | ngắn |
| Kẹt cứng | thấp | gần 100% | gần 0 | rất dài |

**Thời gian hành trình trung bình:** T̄ = L / v_s

**Ví dụ** với L = 10 km:

- Đường vắng, v_s = 100 km/h: T̄ = 0,1 giờ = **6 phút**.
- Ùn tắc nặng, v_s = 5 km/h: T̄ = 2 giờ = **120 phút**.
- Khi dòng xe đứng yên (v_s = 0), không tính được thời gian hành trình hữu hạn.

**Kết luận:** luôn đọc q kèm Occ hoặc v (cùng với thời gian hành trình T̄), không đánh giá tình trạng giao thông chỉ từ q.
