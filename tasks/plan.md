# Implementation Plan: Trợ lý hỏi-đáp (web) cho nhân viên quán

Nguồn: [SPEC.md](../SPEC.md) v5. Danh sách việc chi tiết: [todo.md](todo.md).

## Overview

Web chat dùng Gradio. Công thức được trả lời qua RAG. Lịch làm và checklist được đọc trực tiếp từ sheet rồi đưa vào prompt. LLM và embedding dùng Gemini free tier. Khi phát triển thì chạy trên máy, xong thì deploy lên Hugging Face Spaces, có mật khẩu.

## Architecture Decisions

- **Làm phần rủi ro trước.** Task 1 kiểm tra Gemini và việc tải CSV từ sheet công khai trước khi viết logic.
- **Mỗi task thêm một loại câu hỏi hoàn chỉnh (vertical slice).** Mỗi task xong là hỏi được thêm một loại câu qua `ask.py`. `ask.py` và `app.py` dùng chung hàm `answer(question)`.
- **Fixture lấy từ sheet thật.** `sheets.py --dump` lưu giá trị thô vào `tests/fixtures/`. Test chạy offline trên các file này.
- **Không dùng vector DB, không dùng framework.** Tự viết bằng numpy để thấy rõ RAG hoạt động thế nào.
- **Dữ liệu menu không nằm trong Space công khai.** Lưu trong dataset riêng tư trên Hugging Face, Space tải về bằng `HF_TOKEN`.

## Dependency Graph

```
Task 0 (làm tay)
  └─ Task 1 (smoke: Gemini + CSV)
       └─ Task 2 (parse menu + dump fixture)
            └─ Task 3 (RAG công thức qua ask.py)
                 ├─ Task 4 (checklist)
                 └─ Task 5 (lịch làm)
                      └─ Task 6 (app.py Gradio chạy trên máy)  ← cần cả 4 và 5
                           └─ Task 7 (bộ đánh giá 15 câu)
                                └─ Task 8 (deploy lên Spaces)
```

## Task List

### Phase 1: Nền móng
- [x] Task 0: Chuẩn bị key và dữ liệu (làm tay)
- [x] Task 1: Smoke test Gemini + tải CSV
- [x] Task 2: Parse menu

### Checkpoint 1
- [ ] `pytest` pass, smoke OK, bạn xác nhận dữ liệu parse ra đúng

### Phase 2: RAG + các loại câu hỏi
- [x] Task 3: Hỏi công thức qua `ask.py`
- [ ] Task 4: Checklist
- [ ] Task 5: Lịch làm

### Checkpoint 2
- [ ] `ask.py` trả lời đúng cả 3 loại câu hỏi

### Phase 3: Web + đánh giá + deploy
- [ ] Task 6: Web Gradio chạy trên máy
- [ ] Task 7: Bộ đánh giá 15 câu
- [ ] Task 8: Deploy lên Hugging Face Spaces

### Checkpoint 3 (xong)
- [ ] Đạt hết Success Criteria trong SPEC.md

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| URL gviz làm rỗng các cột trộn kiểu dữ liệu | Medium | Task 1 kiểm tra; nếu bị thì chuyển sang `gspread` + API key |
| Tên model Gemini hoặc hạn mức free tier đã thay đổi | Medium | Task 1 kiểm tra; tên model đặt trong `.env` |
| Ô gộp hoặc ảnh làm CSV ra dữ liệu lạ | Medium | Task 2 dump dữ liệu thật để xem trước khi viết parser |
| Lộ dữ liệu menu qua tab Files của Space công khai | High | Dùng dataset riêng tư + `HF_TOKEN`; Task 8 kiểm tra bằng cửa sổ ẩn danh |
| `auth` của Gradio không chạy trên Spaces | Medium | Task 8 kiểm tra; nếu lỗi thì tự làm ô nhập mật khẩu bằng `gr.Blocks` |
| Space ngủ, lần mở đầu chậm | Low | Chấp nhận; nói trước với nhân viên |

## Open Questions

Không có.
