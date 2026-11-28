"""Phần G của RAG: ghép tài liệu tìm được vào prompt rồi gọi Gemini."""
import os
from datetime import datetime, timedelta, timezone

from google import genai

import rag
import sheets

VN_TZ = timezone(timedelta(hours=7))  # Việt Nam không đổi giờ theo mùa
WEEKDAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ Nhật"]
NOT_FOUND = "Không tìm thấy trong tài liệu của quán"


def today_vn(now: datetime | None = None) -> str:
    now = now or datetime.now(VN_TZ)
    return f"{WEEKDAYS[now.weekday()]}, {now:%d/%m/%Y %H:%M}"


def build_prompt(question: str, chunks: list[str], today: str, checklist: str = "") -> str:
    docs = "\n\n---\n\n".join(chunks)
    return f"""Bạn là trợ lý cho nhân viên một quán cà phê. Trả lời bằng tiếng Việt, ngắn gọn, dễ đọc trên điện thoại.

Quy tắc:
- CHỈ dùng thông tin trong phần TÀI LIỆU. Không dùng kiến thức bên ngoài, không bịa định lượng.
- Nếu tài liệu không có câu trả lời, trả lời đúng câu: "{NOT_FOUND}".
- Tên món trong tài liệu có thể viết tắt hoặc sai chính tả (vd "AME" = Americano, "CAPUCHINO" = Cappuccino, "PLATWHITE" = Flat White). Người hỏi cũng có thể gõ sai chính tả, không dấu, hoặc gọi tên đầy đủ. Nếu một món trong TÀI LIỆU rõ ràng là món được hỏi theo cách đó, hãy trả lời bằng món đó và nêu tên món như trong tài liệu.
- Nếu món ghi "(chưa có trong tài liệu)" ở công thức, nói rõ là chưa có công thức. Nếu tên món ghi "TẠM DỪNG", nhắc điều đó.
- Công thức: liệt kê định lượng và các bước theo đúng tài liệu, kèm lưu ý nếu có.
- Checklist: "hôm nay", "mai", "hôm qua" tính theo ngày Hôm nay bên dưới. Hỏi việc của một ca thì nêu cả việc vệ sinh theo ngày của ca đó (nếu có) và quy trình của ca đó khi được hỏi chung.
- Chỉ trả lời phần được hỏi, không liệt kê thông tin không liên quan.

Hôm nay: {today}

TÀI LIỆU:
## CÔNG THỨC (các món gần với câu hỏi nhất)
{docs}

## CHECKLIST
{checklist or "(không có)"}

CÂU HỎI: {question}"""


def answer(question: str) -> str:
    try:
        checklist = sheets.read_checklist()
    except Exception as e:  # mất mạng / link bị khoá: vẫn trả lời được công thức
        checklist = f"(Không tải được checklist lúc này: {e})"
    prompt = build_prompt(question, rag.retrieve(question), today_vn(), checklist)
    client = genai.Client()
    reply = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"), contents=prompt
    )
    return (reply.text or "").strip()
