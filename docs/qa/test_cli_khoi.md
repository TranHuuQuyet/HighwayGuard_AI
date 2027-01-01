# Kết quả TC-CLI-01 — Bộ kiểm thử tự động (Unit Tests)
7 failed, 99 passed in 8.72s

# TC-CLI-02 — Chạy CLI clip bám đuôi / tạt đầu
Chạy không lỗi, xuất outputs/test_danger.mp4 có viền cam/đỏ

# TC-CLI-03 — Chạy CLI clip đường thoáng
HighwayGuard AI Summary | device=cpu | frames=150 | avg_fps=9.23 | avg_infer_ms=99.62 | unique_tracks=17 | lead_frames=57 | warning_frames=2 | danger_frames=0 | alerts=1 | audio_cues=0 | audio_muxed=False

# TC-CLI-04 — Chạy CLI tắt âm thanh & tắt overlay:
Xuất video im lặng, không crash.
WARNING not enough matching points
HighwayGuard AI Summary | device=cpu | frames=60 | avg_fps=7.04 | avg_infer_ms=119.97 | unique_tracks=4 | lead_frames=0 | warning_frames=0 | danger_frames=0 | alerts=0 | audio_cues=0 | audio_muxed=False
Annotated video saved to: outputs\test_silent.mp4

# TC-CLI-05 — Kịch bản biên
[ERROR] Video file does not exist: khong_ton_tai.mp4