"""Hỏi thử trong terminal.
  python ask.py "Bạc xỉu pha sao?"         -> câu trả lời
  python ask.py --top "capuchino"          -> chỉ xem 3 món tìm được (không gọi LLM)
"""
import sys

from dotenv import load_dotenv

import llm
import rag

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    args = sys.argv[1:]
    if args and args[0] == "--top":
        for q in args[1:]:
            names = [c.splitlines()[1].removeprefix("Món: ") for c in rag.retrieve(q)]
            print(f"{q!r:28} -> {names}")
    else:
        print(llm.answer(" ".join(args)))
