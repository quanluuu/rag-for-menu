"""Phần G của RAG: ghép tài liệu tìm được vào prompt rồi gọi Gemini."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from google import genai
from google.genai import types

import rag
import sheets

VN_TZ = timezone(timedelta(hours=7))  # Việt Nam không đổi giờ theo mùa
NOT_FOUND = "Không tìm thấy trong tài liệu của quán"


def today_vn(now: datetime | None = None) -> str:
    now = now or datetime.now(VN_TZ)
    return f"{sheets.WEEKDAYS[now.weekday()]}, {now:%d/%m/%Y %H:%M}"


def build_prompt(question: str, chunks: list[str], today: str, checklist: str = "", schedule: str = "") -> str:
    docs = "\n\n---\n\n".join(chunks)
    return f"""Bạn là trợ lý cho nhân viên một quán cà phê. Trả lời bằng tiếng Việt, ngắn gọn, dễ đọc trên điện thoại.

Quy tắc:
- CHỈ dùng thông tin trong phần TÀI LIỆU. Không dùng kiến thức bên ngoài, không bịa định lượng.
- Nếu tài liệu không có câu trả lời, trả lời đúng câu: "{NOT_FOUND}".
- Tên món trong tài liệu có thể viết tắt hoặc sai chính tả (vd "AME" = Americano, "CAPUCHINO" = Cappuccino, "PLATWHITE" = Flat White). Người hỏi cũng có thể gõ sai chính tả, không dấu, hoặc gọi tên đầy đủ. Nếu một món trong TÀI LIỆU rõ ràng là món được hỏi theo cách đó, hãy trả lời bằng món đó và nêu tên món như trong tài liệu.
- Nếu món ghi "(chưa có trong tài liệu)" ở công thức, nói rõ là chưa có công thức. Nếu tên món ghi "TẠM DỪNG", nhắc điều đó.
- Công thức: liệt kê định lượng và các bước theo đúng tài liệu, kèm lưu ý nếu có.
- "hôm nay", "mai", "hôm qua", "thứ X" tính theo ngày Hôm nay bên dưới.
- Checklist: hỏi việc của một ca thì nêu việc vệ sinh theo ngày của ca đó (nếu có), và quy trình của ca đó khi được hỏi chung.
- Lịch làm: trả lời theo đúng ngày trong LỊCH LÀM, ghi giờ vào–giờ ra. Hỏi "sáng/chiều/tối ai làm" thì chép ĐỦ dòng "Có mặt buổi sáng/chiều/tối" của ngày đó. Hỏi "ca sáng/chiều/tối" thì chép dòng "Ca sáng/chiều/tối". Hỏi giờ của một người thì nêu giờ vào–giờ ra của người đó. Tên người hỏi có thể không dấu. Ngày ghi "(không ai)" nghĩa là lịch chưa có ai cho ngày đó; ngày không có trong LỊCH LÀM thì nói chưa có lịch.
- Chỉ trả lời phần được hỏi, không liệt kê thông tin không liên quan.

Hôm nay: {today}

TÀI LIỆU:
## CÔNG THỨC (các món gần với câu hỏi nhất)
{docs}

## CHECKLIST
{checklist or "(không có)"}

## LỊCH LÀM
{schedule or "(không có)"}

CÂU HỎI: {question}"""


def _safe(fn, what: str) -> str:
    try:
        return fn()
    except Exception as e:  # mất mạng / link bị khoá: vẫn trả lời được phần còn lại
        return f"(Không tải được {what} lúc này: {e})"


def answer(question: str) -> str:
    now = datetime.now(VN_TZ)
    with ThreadPoolExecutor() as pool:  # 3 lần gọi mạng độc lập -> chạy song song
        chunks = pool.submit(rag.retrieve, question)
        checklist = pool.submit(_safe, sheets.read_checklist, "checklist")
        # Câu hỏi nhắc ngày cụ thể -> chỉ đưa lịch của những ngày đó (model lite hay bỏ sót khi lịch dài)
        days = sheets.dates_in_question(question, now.date())
        schedule = pool.submit(_safe, lambda: sheets.read_schedule(now.date(), days), "lịch làm")
        prompt = build_prompt(question, chunks.result(), today_vn(now), checklist.result(), schedule.result())
    client = genai.Client()
    reply = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        contents=prompt,
        # temperature=0: chép đúng tài liệu (mặc định đôi khi bỏ sót mục), và nhanh hơn
        config=types.GenerateContentConfig(temperature=0),
    )
    return (reply.text or "").strip()
