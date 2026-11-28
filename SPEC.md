# Spec: Trợ lý hỏi-đáp (web) cho nhân viên quán

Trạng thái: **NHÁP v5, chờ duyệt**. Đổi kênh từ Zalo sang web. Ngày: 2026-11-28.

## Đã chốt

1. **Kênh:** trang web chat dùng Gradio, deploy lên **Hugging Face Spaces** (miễn phí, không cần thẻ), có mật khẩu chung cho nhân viên. Khi phát triển, chạy trên máy bằng `python app.py`.
2. Ba bảng nằm ở **3 file Google Sheets riêng**:
   - **Lịch làm, checklist:** link công khai ("Anyone with the link"). App đọc trực tiếp qua URL xuất CSV, không cần key. ID của 2 file đặt trong `.env`.
   - **Menu (công thức):** file riêng tư, bạn chỉ có quyền xem. Bạn tự tải tab công thức về bằng File → Download → `.csv`, lưu thành `data/menu.csv`. Khi có món mới thì tải lại rồi chạy `ingest.py`.
3. **File lịch làm:**
   - Mỗi tháng một tab. App tìm tab tên `Tháng {m}/{yyyy}` (vd `Tháng 11/2026`) trước, không có thì tìm `Tháng {m}`.
   - Trong một tab, các tuần xếp nối tiếp từ trên xuống. App tách từng khối tuần theo dòng tiêu đề `Thứ 2 … Chủ Nhật`.
   - App lấy khối tuần có chứa ngày hôm nay (dựa vào dòng ngày, vd `02/11`…`08/11`), và lấy thêm khối tuần sau nếu đã có.
4. **Checklist:** đọc tab đầu tiên của file checklist.
5. **LLM và embedding:** Gemini API free tier, SDK `google-genai`. Chủ quán chấp nhận rủi ro quyền riêng tư của free tier.
6. **Ngôn ngữ:** Python 3.13.

## Objective

Nhân viên mở link web, nhập mật khẩu chung, hỏi bằng tiếng Việt, nhận câu trả lời ngắn và đúng:

- **Công thức:** "Bạc xỉu nóng pha sao?" → các bước, định lượng, lưu ý về cốc.
- **Lịch làm:** "Thứ 3 ai làm ca sáng?", "Hôm nay <tên> vào mấy giờ?" → lấy từ lịch **mới nhất** trên sheet.
- **Checklist:** "Ca tối thứ 5 cần làm gì?" → danh sách việc vệ sinh.
- **Không có trong dữ liệu:** trả lời "Không tìm thấy trong tài liệu của quán", không bịa.

Mục tiêu phụ: chủ dự án học RAG bằng cách tự xây từng bước (chia đoạn → embedding → tìm kiếm → sinh câu trả lời).

## Dữ liệu sheet (theo ảnh chụp ngày 2026-11-28)

| Bảng | Cấu trúc | Cách xử lý |
|---|---|---|
| **Menu** (`data/menu.csv`) | Các cột: `NHÓM` (gộp ô qua nhiều dòng) · `TÊN` · `HÌNH ẢNH` · `CÔNG THỨC` (có món chia 2 cột con `ĐÁ`/`NÓNG`, có món chỉ 1 ô) · `LOẠI CỐC` (ảnh) · `LƯU Ý` | **Dùng RAG.** Mỗi món thành một đoạn văn bản: nhóm + tên + đá + nóng + lưu ý. Bỏ các cột ảnh. Ô `NHÓM` bị gộp thì điền giá trị xuống các dòng dưới (forward-fill). |
| **Lịch làm** (file công khai, mỗi tháng một tab) | Mỗi dòng là một nhân viên (`TÊN`, `VỊ TRÍ`). Một người có thể chiếm 2 dòng (ca gãy, ô tên bị gộp). Các cột là Thứ 2 → Chủ Nhật, kèm ngày, mỗi ngày có `IN`/`OUT`. Có thêm cột `TỔNG GIỜ` và `HỖ TRỢ`. | **Không dùng RAG.** Mỗi lần hỏi, app tải lại sheet, chuyển thành văn bản rồi đưa nguyên vào prompt. Bỏ cột `HỖ TRỢ` (tiền). Chuẩn hoá giờ về dạng `HH:MM`. |
| **Checklist** (file công khai) | Mỗi dòng là một ca (`CA SÁNG`/`CHIỀU`/`TỐI`, ô gộp). Các cột là Thứ 2 → Chủ Nhật. Mỗi ô là một việc. | **Không dùng RAG.** Bảng chỉ khoảng 30 việc, đưa nguyên vào prompt theo dạng "Thứ 5 – Ca tối: …". |

Mỗi prompt kèm **ngày giờ hiện tại** theo múi giờ `Asia/Ho_Chi_Minh`.

## Kiến trúc

```
Trình duyệt (điện thoại nhân viên)
        │  mật khẩu chung
        ▼
app.py (Gradio ChatInterface) ──> answer(câu hỏi)
                                       │
          ┌────────────────────────────┼─────────────────────────┐
          ▼                            ▼                         ▼
 rag.search(câu hỏi, k=3)     sheets.read_schedule()      llm.answer(câu hỏi,
 (menu, index dựng sẵn)       sheets.read_checklist()      món tìm được, lịch,
                              (tải CSV mỗi lần hỏi)        checklist, hôm nay)
```

- **Ingest** (chạy tay trên máy, mỗi khi menu đổi): đọc `data/menu.csv` → tách thành từng món → gọi Gemini embedding → lưu `data/index.npy` và `data/chunks.json`.
- **Deploy:** đẩy code lên Space công khai. Ba file `data/*` đẩy lên **một dataset riêng tư** trên Hugging Face. Khi khởi động, Space tải 3 file này về bằng `HF_TOKEN` (đặt trong Secrets của Space). Lý do: file trong Space công khai thì ai cũng xem được.

## Tech Stack

| Phần | Lựa chọn | Ghi chú |
|---|---|---|
| Giao diện web | `gradio` (`ChatInterface`, `launch(auth=...)`) | Task 1 kiểm tra `auth` hoạt động trên Spaces |
| Hosting | Hugging Face Spaces, gói CPU miễn phí | Lâu không dùng thì Space ngủ; lần mở đầu tiên chờ khoảng 30 giây |
| Dữ liệu menu trên Spaces | Dataset riêng tư trên HF, tải về bằng `huggingface_hub` | |
| Lịch làm + checklist | `requests` tải `https://docs.google.com/spreadsheets/d/{ID}/gviz/tq?tqx=out:csv&sheet={tên tab}`, đọc bằng module `csv` | Không cần key. Nếu cột bị rỗng do trộn kiểu dữ liệu, chuyển sang `gspread` + API key |
| LLM + Embedding | Gemini API free tier, SDK `google-genai` | Tên model đặt trong `.env` (`GEMINI_MODEL`, `GEMINI_EMBED_MODEL`), Task 1 kiểm tra |
| Tìm kiếm | `numpy`, cosine similarity | |
| Test | `pytest` | |

## Commands

```
Cài đặt:   python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt
Ingest:    python ingest.py                         # dựng lại index menu
Hỏi thử:   python ask.py "Bạc xỉu nóng pha sao?"    # hỏi trong terminal
Đánh giá:  python ask.py --eval                     # chạy 15 câu mẫu
Chạy web:  python app.py                            # http://localhost:7860
Test:      python -m pytest -q
```

## Project Structure

```
SPEC.md
requirements.txt
.env.example        → mẫu biến môi trường (không chứa secret thật)
sheets.py           → đọc menu.csv; tải CSV lịch/checklist (chọn tab tháng); xử lý ô gộp
ingest.py           → món → đoạn văn bản → embedding → data/
rag.py              → load index, search(question, k)
llm.py              → dựng prompt, gọi Gemini, answer(question)
ask.py              → CLI hỏi thử + --eval
app.py              → giao diện Gradio; trên Spaces thì tải data/ từ dataset riêng tư
data/               → menu.csv, index.npy, chunks.json (không commit, không đẩy lên Space)
tests/              → pytest + fixtures/ (giá trị các ô lấy từ sheet thật)
```

## Code Style

Viết hàm nhỏ, có type hint. Không tạo class khi chưa cần. Cấu hình đặt qua biến môi trường.

```python
def recipe_to_chunk(r: dict[str, str]) -> str:
    """Một món -> đoạn văn bản tự đọc hiểu được."""
    parts = [f"Nhóm: {r['nhom']}", f"Món: {r['ten']}"]
    parts.append(f"Công thức:\n{r['cong_thuc'] or '(chưa có trong tài liệu)'}")
    if r["luu_y"]:
        parts.append(f"Lưu ý: {r['luu_y']}")
    return "\n".join(parts)
```

- Tên hàm/biến: tiếng Anh hoặc tiếng Việt không dấu, dạng `snake_case`. Prompt và câu trả lời: tiếng Việt.
- `.env` và Secrets của Space chứa: `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_EMBED_MODEL`, `SCHEDULE_SHEET_ID`, `CHECKLIST_SHEET_ID`, `APP_PASSWORD`, `HF_TOKEN`, `HF_DATA_REPO`.

## Testing Strategy

- **Unit test (pytest, không gọi API thật):**
  - `sheets.py`:
    - chọn tab (thử `Tháng 11/2026` trước, rồi `Tháng 11`);
    - tách nhiều khối tuần và chọn đúng tuần chứa hôm nay;
    - forward-fill ô gộp (`NHÓM`, nhân viên có 2 dòng, `CA`);
    - món có 1 ô công thức và món có 2 cột `ĐÁ`/`NÓNG`;
    - chuẩn hoá giờ;
    - bỏ cột `HỖ TRỢ`.
  - `recipe_to_chunk`, và `rag.search` chạy trên vector giả.
- **Bộ đánh giá** `tests/questions.yaml`: 15 câu, có đáp án lấy từ ảnh thật. Ví dụ:
  - "<món> đá bao nhiêu <nguyên liệu>?" → đúng định lượng trong menu
  - "Thứ 4 ai làm 07:30?" → đúng danh sách trong lịch
  - "Thứ 5 ca tối làm gì?" → đúng các việc trong checklist
  - Câu ngoài phạm vi → "không tìm thấy"

  Chạy bằng `python ask.py --eval`. Lệnh này có gọi Gemini.
- **Kiểm tra thủ công:** mở web trên điện thoại, hỏi 5 câu.

## Boundaries

- **Luôn làm:**
  - Chạy `pytest` trước khi báo xong.
  - Chỉ trả lời từ dữ liệu sheet.
  - Ghi log khi gặp lỗi, không để app chết.
  - Khi Gemini trả lỗi 429, báo "đang bận, thử lại sau".
- **Hỏi trước khi làm:**
  - Thêm thư viện mới.
  - Đổi model.
  - Đổi nơi hosting.
  - Đổi cấu trúc sheet.
- **Không bao giờ:**
  - Commit `.env`, token hay `data/`.
  - Đẩy `menu.csv`, `chunks.json` hoặc `index.npy` lên Space công khai.
  - Ghi vào Google Sheets.
  - Gửi cột `HỖ TRỢ` cho LLM.
  - Chạy app công khai mà không có mật khẩu.
  - Ghi định lượng công thức thật, tên nhân viên hay giờ làm thật vào code, test hoặc tài liệu được commit. Test dùng dữ liệu giả.

## Ngoài phạm vi

- Zalo hay các kênh chat khác.
- Tính định lượng; quản lý kho.
- Sửa sheet qua app.
- Hiển thị ảnh món hoặc ảnh cốc.
- Tài khoản riêng cho từng nhân viên.
- Tự động nhắc ca.
- Tên miền riêng.

## Success Criteria

1. `python ask.py --eval` trả lời đúng ít nhất 13/15 câu.
2. Câu hỏi ngoài dữ liệu được trả lời "không tìm thấy", không bịa.
3. Sửa lịch trên Google Sheets xong, câu hỏi tiếp theo phản ánh lịch mới ngay, không cần chạy ingest.
4. Mở link Space trên điện thoại:
   - phải nhập mật khẩu;
   - trả lời trong vòng 10 giây (không tính lần đánh thức Space đang ngủ).
5. Không thể xem `menu.csv` hay `chunks.json` từ tab Files của Space công khai.
6. Chi phí 0đ: Spaces CPU miễn phí, Gemini free tier.
7. `python -m pytest -q` pass.

## Rủi ro

- **Quyền riêng tư:** Ở free tier, Google có thể dùng dữ liệu gửi qua API để cải thiện sản phẩm. Chủ quán đã chấp nhận.
- **Link và mật khẩu bị lộ:** người ngoài sẽ xem được công thức và lịch. Đổi `APP_PASSWORD` trong Secrets rồi restart Space là xong.
- **Hạn mức free tier** của Gemini và Spaces có thể thay đổi. Hiện tại (28/11/2026): `gemini-3.5-flash-lite` cho 15 request/phút.
- **Menu lỗi thời:** nếu quên tải lại `menu.csv` rồi ingest và đẩy lên dataset, app sẽ trả lời theo công thức cũ.
- **Link công khai bị khoá:** app không đọc được lịch và checklist nữa, sẽ báo lỗi rõ ràng.
- **Chưa có tab tháng mới:** app trả lời "chưa có lịch tháng này".
- **Cấu trúc sheet thay đổi:** test chạy trên fixture sẽ phát hiện.

## Open Questions

Không có.
