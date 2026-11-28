# Todo: Trợ lý hỏi-đáp (web) cho nhân viên quán

Xem [plan.md](plan.md) và [SPEC.md](../SPEC.md).

## Task 0: Chuẩn bị key và dữ liệu (bạn làm tay) — XONG (còn tài khoản Hugging Face, cần trước Task 8)

**Acceptance criteria:**
- [ ] Có `GEMINI_API_KEY` từ Google AI Studio (aistudio.google.com).
- [ ] Có ID của file lịch làm và file checklist (đoạn giữa `/d/` và `/edit` trong URL).
- [ ] Đã tải file menu: mở đúng tab công thức → File → Download → Comma-separated values (.csv), lưu thành `d:\QUAN\code stuff\rag\data\menu.csv`.
- [ ] (Chỉ cần trước Task 8) Có tài khoản Hugging Face (huggingface.co), không cần thẻ.

**Verification:** Các giá trị đã được điền vào `.env` (file này tạo ở Task 1).

**Dependencies:** None · **Scope:** XS (làm tay)

---

## Task 1: Smoke test Gemini + tải CSV — XONG

Kết quả: `python smoke.py` đạt 5/5 mục. Model đang dùng: `gemini-3.8-flash` và `gemini-embedding-2` (`gemini-2.5-flash` đã ngừng cho người dùng mới). Gọi gviz với `headers=0` để giữ nguyên các dòng thô.

**Description:** Dựng khung dự án và viết một script kiểm tra các dịch vụ bên ngoài. Kiểm tra luôn tên model Gemini và hạn mức free tier hiện tại.

**Acceptance criteria:**
- [ ] Gemini trả lời được một câu và trả về vector embedding cho một câu.
- [ ] Tải được CSV của tab `Tháng 11/2026` (file lịch) và tab đầu tiên của file checklist qua URL gviz. Các cột giờ `IN`/`OUT` **không bị rỗng**.
- [ ] Đọc được `data/menu.csv`.

**Verification:** `python smoke.py` in OK cho cả 3 mục.

**Dependencies:** Task 0

**Files:** `requirements.txt`, `.env.example`, `.gitignore`, `smoke.py`

**Scope:** S

---

## Task 2: Parse menu — XONG

Kết quả:
- Parse ra 43 món; 7 test pass.
- Thay đổi so với kế hoạch:
  - Trả về `{nhom, ten, cong_thuc, luu_y}`. Hai ô công thức giữ nguyên nhãn ghi trong ô (ĐÁ/NÓNG, "Công thức táo Amori"…), vì không phải món nào cũng chia ĐÁ/NÓNG.
  - Dòng tiêu đề phụ (vd "CÔNG THỨC MẺ LỚN") được gắn làm nhãn cho các ô bên dưới.
  - Dump ghi vào `data/dump/` (không commit), không ghi vào `tests/fixtures/`, vì có dữ liệu riêng tư.
  - Test dùng các dòng mẫu rút gọn viết thẳng trong file test.

**Description:** `sheets.py` đọc `data/menu.csv` và trả về danh sách món `{nhom, ten, da, nong, luu_y}`. Cần xử lý các trường hợp sau:
- `NHÓM` bị gộp ô.
- Có món chỉ 1 ô công thức, có món tách 2 cột `ĐÁ`/`NÓNG`.
- Bỏ các cột ảnh.

Lệnh `--dump` lưu dữ liệu thô của cả 3 nguồn vào fixture.

**Acceptance criteria:**
- [ ] `python sheets.py --dump` ghi ra `tests/fixtures/{recipes,checklist,schedule}.json`.
- [ ] Parse ra đủ các món Đen, Nâu, Bạc xỉu, Mây, Biển…, và món nào cũng có `nhom`.
- [ ] Món Mây (chỉ có 1 ô công thức) không bị mất nội dung.

**Verification:** `python -m pytest -q tests/test_recipes.py`

**Dependencies:** Task 1

**Files:** `sheets.py`, `tests/test_recipes.py`, `tests/fixtures/*.json`

**Scope:** S

---

## Checkpoint 1
- [ ] `python -m pytest -q` pass
- [ ] Bạn xem lại dữ liệu đã parse và xác nhận đúng

---

## Task 3: Hỏi công thức qua `ask.py` (RAG đầy đủ) — XONG

Kết quả:
- 12 test pass. Ingest 43 món, vector 3072 chiều.
- Tìm kiếm: tất cả câu thử đều ra đúng món ở vị trí **số 1**, kể cả các câu gõ sai chính tả hoặc không dấu ("bac xiu", "cappuccino", "pumpkin spice", "flat white", "cafe muối" → BIỂN). Vì vậy không cần `difflib`.
- Trả lời: đúng định lượng, đúng câu "không tìm thấy" (pizza), "chưa có" (trà khế), có nhắc "TẠM DỪNG" (ginger coffee). Mỗi câu khoảng 4 giây.
- Đổi model mặc định sang `gemini-3.5-flash-lite`. Lý do: `gemini-3.8-flash` bị lỗi 503 quá tải, có câu mất 236 giây. `gemini-3.5-flash` chạy được nhưng mất 12 giây.
- Gửi embedding dạng `list[Content]`. Nếu gửi `list[str]`, `gemini-embedding-2` sẽ gộp tất cả thành 1 vector.
- Còn tồn đọng cho Task 6: khi gặp lỗi 503 thì thử lại bằng model dự phòng.

**Description:** Làm trọn luồng RAG cho công thức:
- `ingest.py`: chia menu thành đoạn, tạo embedding, lưu `data/index.npy` và `data/chunks.json`.
- `rag.search`: tìm top-3 đoạn liên quan bằng cosine similarity.
- `llm.answer`: dựng prompt kèm luật "chỉ trả lời từ tài liệu", gọi Gemini.
- `ask.py`: dòng lệnh để hỏi thử.

**Acceptance criteria:**
- [ ] `python ask.py "Bạc xỉu đá bao nhiêu sữa đặc?"` trả lời đúng định lượng trong menu.
- [ ] `python ask.py "Quán có bán pizza không?"` trả lời "không tìm thấy".
- [ ] Hỏi "cafe muối" thì món Biển nằm trong top-3.
- [ ] Mỗi đoạn văn bản có thêm dòng `Tên không dấu: ...`.
- [ ] Gõ sai chính tả hoặc không dấu vẫn tìm ra món trong top-3: "bac xiu", "cappuccino", "pumpkin spice", "flat white". Câu nào trượt thì thêm bước dò tên gần đúng bằng `difflib` để chắc chắn món đó có trong kết quả.

**Verification:** `python -m pytest -q` (test `recipe_to_chunk` và `search` trên vector giả); chạy tay 3 câu trên.

**Dependencies:** Task 2

**Files:** `ingest.py`, `rag.py`, `llm.py`, `ask.py`, `tests/test_rag.py`

**Scope:** M

---

## Task 4: Checklist — XONG

Kết quả:
- 20 test pass.
- Tab checklist có **2 bảng**:
  - Việc vệ sinh theo thứ × ca.
  - Quy trình làm việc của 3 ca. CSV không có tên các khối này, nên tên ca được gán theo thứ tự sáng/chiều/tối. Thứ tự này đã kiểm tra bằng nội dung: khối đầu có "Khởi động hệ thống đèn", khối cuối có "Khóa cửa".
- Danh sách việc ở cột 9, nằm dưới dòng "NGƯỜI THỰC HIỆN", là danh sách gợi ý, nên bỏ qua.
- Checklist được đọc lại mỗi lần có câu hỏi (khoảng 4.000 ký tự). Nếu không tải được thì vẫn trả lời được công thức.
- Thời gian trả lời khoảng 4–6 giây.

**Description:** `sheets.read_checklist()` chuyển bảng checklist thành văn bản dạng "Thứ 5 – Ca tối: …", có forward-fill cho ô `CA` bị gộp. Văn bản này đưa vào prompt cùng với ngày hôm nay.

**Acceptance criteria:**
- [ ] Hỏi "Thứ 5 ca tối làm gì?" trả lời đúng các việc trong checklist.
- [ ] Hỏi "Hôm nay ca sáng làm gì?" trả lời đúng thứ của ngày chạy.

**Verification:** `pytest` trên fixture; chạy tay 2 câu bằng `ask.py`.

**Dependencies:** Task 3

**Files:** `sheets.py`, `llm.py`, `tests/test_checklist.py`

**Scope:** S

---

## Task 5: Lịch làm — XONG

Kết quả:
- 30 test pass (lịch: 8 test, dữ liệu giả). Trả lời đúng các câu hỏi lịch: theo thứ, "hôm nay", gõ tên không dấu, "ca tối", "tuần sau".
- Cách đọc lịch: lấy từ thứ Hai tuần này đến hết tuần sau (14 ngày). Nếu khoảng này nằm trên 2 tháng thì đọc cả 2 tab tháng.
  - Ngày thuộc tháng nào thì ưu tiên lấy từ tab của tháng đó.
  - Bỏ qua bảng tổng giờ ở cuối tab và 2 cột TỔNG GIỜ / HỖ TRỢ.
- Phát hiện: khi tab không tồn tại, gviz **âm thầm trả về tab đầu tiên**. Để không đọc nhầm tab, code kiểm tra ngày ở cột 2 có đúng là thứ Hai của năm đó không. Nếu sai thì bỏ tab đó (cách này cũng loại được tab "Tháng m" cũ của năm trước).
- Tăng tốc: tìm kiếm, tải checklist và tải lịch chạy song song (trước đây tuần tự mất khoảng 3,6s, nay còn khoảng 1,6s).
- Đặt `temperature=0`: trước đó model lite thỉnh thoảng bỏ sót một việc trong checklist (2/5 lần). Sau khi đổi thì đúng 9/9 lần, và Gemini trả lời nhanh hơn (khoảng 1s).
- Thời gian trả lời một câu thường khoảng 5–6s, nhưng có lúc lên 24–26s do API Gemini dao động. Task 6 sẽ xử lý bằng timeout và model dự phòng.
- Bổ sung sau khi bạn thử:
  - Chia ca theo quy tắc của quán: vào lúc 07:30 là ca sáng, ra từ 21:30 trở đi là ca tối, còn lại là ca chiều.
  - Mỗi ngày ghi sẵn 2 cách xem: "Có mặt buổi sáng/chiều/tối" (ai đang làm trong buổi đó, sáng trước 12:00, chiều 12:00–17:00, tối sau 17:00) và "Ca sáng/chiều/tối".
  - `dates_in_question` đọc ngày trong câu hỏi: "nay", "mai", "mốt", "hôm qua", "thứ X", "chủ nhật", "tuần này", "tuần sau", "dd/mm". Câu hỏi nhắc ngày nào thì prompt chỉ đưa lịch của ngày đó. Nếu đưa nguyên lịch 14 ngày, model lite hay bỏ sót người.
- Hạn mức free tier: `gemini-3.5-flash-lite` cho **15 request/phút**, vượt thì nhận lỗi 429. Task 6 phải báo "đang bận".
- Trong file checklist, CSV gviz làm mất các ô chữ nằm lẫn trong cột phần lớn là giờ (vd "Thứ 2", tiêu đề "Ca Sáng"). Hiện chưa ảnh hưởng đến dữ liệu cần dùng.

**Description:** `sheets.read_schedule(today)` làm các bước sau:
- Chọn tab `Tháng {m}/{yyyy}`; nếu không có thì thử `Tháng {m}`.
- Tách các khối tuần, lấy tuần chứa hôm nay và tuần sau nếu đã có.
- Forward-fill tên nhân viên ở ô bị gộp.
- Chuẩn hoá giờ về `HH:MM`.
- Bỏ cột `HỖ TRỢ`.
- Xuất văn bản dạng "Thứ 4 04/11: <tên> 07:30–12:30; …".

**Acceptance criteria:**
- [ ] Hỏi "Thứ 4 ai làm 07:30?" trả lời đúng danh sách trong lịch.
- [ ] Nhân viên làm ca gãy (2 dòng) có đủ cả 2 ca trong ngày.
- [ ] Không tìm thấy tab tháng thì trả lời "chưa có lịch tháng này".
- [ ] Văn bản gửi LLM không chứa dữ liệu cột `HỖ TRỢ`.

**Verification:** `python -m pytest -q tests/test_schedule.py`; chạy tay 2 câu bằng `ask.py`.

**Dependencies:** Task 3 (không phụ thuộc Task 4)

**Files:** `sheets.py`, `llm.py`, `tests/test_schedule.py`

**Scope:** M

---

## Checkpoint 2
- [ ] `python -m pytest -q` pass
- [ ] `ask.py` trả lời đúng cả 3 loại câu hỏi

---

## Task 6: Web Gradio chạy trên máy

**Description:** `app.py` dùng `gr.ChatInterface` để gọi `answer(question)`, bật `auth` với mật khẩu lấy từ `APP_PASSWORD`. Khi gặp lỗi 503 thì thử lại một lần bằng model dự phòng (`GEMINI_FALLBACK_MODEL`, vd `gemini-3.1-flash-lite`). Khi gặp lỗi 429, hoặc model dự phòng cũng lỗi, thì báo "đang bận, thử lại sau". Lỗi khác thì ghi log và app vẫn chạy tiếp.

**Acceptance criteria:**
- [ ] `python app.py` chạy, mở `http://localhost:7860` thấy trang yêu cầu mật khẩu, nhập đúng thì vào được giao diện chat.
- [ ] Hỏi 3 loại câu hỏi đều trả lời đúng, mỗi câu dưới 10 giây.
- [ ] Sửa lịch trên sheet rồi hỏi lại thì câu trả lời theo lịch mới.

**Verification:** `pytest` cho phần xử lý lỗi; mở thử trên điện thoại cùng Wi-Fi (`http://<IP máy>:7860`).

**Dependencies:** Task 4, 5

**Files:** `app.py`, `requirements.txt`, `tests/test_app.py`

**Scope:** S

---

## Task 7: Bộ đánh giá 15 câu

**Description:** Bộ câu phải có các câu hỏi gọi tên đầy đủ của món viết tắt (vd "americano chanh vàng" → món AME). Viết `tests/questions.yaml` gồm khoảng 5 câu công thức, 4 câu lịch, 3 câu checklist, 3 câu ngoài phạm vi. Chạy bằng `ask.py --eval`, in ra điểm.

**Acceptance criteria:**
- [ ] Đúng ít nhất 13/15 câu.
- [ ] Cả 3 câu ngoài phạm vi đều trả lời "không tìm thấy".

**Verification:** `python ask.py --eval`

**Dependencies:** Task 6

**Files:** `tests/questions.yaml`, `ask.py`

**Scope:** S

---

## Task 8: Deploy lên Hugging Face Spaces

**Description:** Đưa app lên mạng:
- Tạo một dataset **riêng tư**, đẩy `data/menu.csv`, `data/chunks.json` và `data/index.npy` lên đó.
- Tạo một Space Gradio **công khai**, chỉ chứa code.
- Đặt các biến môi trường vào Secrets của Space.
- Khi khởi động, `app.py` tải `data/` từ dataset bằng `HF_TOKEN`.
- Viết `upload_data.py` để mỗi lần đổi menu chỉ cần chạy lại ingest rồi upload.

**Acceptance criteria:**
- [ ] Mở link Space trên điện thoại thấy trang yêu cầu mật khẩu, nhập đúng thì hỏi đáp chạy được.
- [ ] Mở cửa sổ ẩn danh, vào tab Files của Space: **không thấy** `menu.csv`, `chunks.json`, `index.npy`.
- [ ] Mở cửa sổ ẩn danh, vào URL của dataset: báo 404 hoặc yêu cầu đăng nhập.

**Verification:** Kiểm tra tay 3 mục trên, rồi hỏi thử 5 câu trên điện thoại.

**Dependencies:** Task 7

**Files:** `app.py`, `upload_data.py`, `README.md` (phần đầu cấu hình Space)

**Scope:** S

---

## Checkpoint 3 (xong)
- [ ] Đạt hết Success Criteria trong SPEC.md
- [ ] `.env` và `data/` không nằm trong git, cũng không nằm trong Space
