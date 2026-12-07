#!/usr/bin/env python3
"""Имитатор Qwen3.8 для тестов: Ollama /api/chat (NDJSON-поток) и OpenAI-совместимый /v1/chat/completions (SSE c reasoning_content, как Model Studio).
Режим — файл /tmp/mockmode: normal | bad | flaky (первый запрос каждого этапа — 503) | slow (долгое «рассуждение»)."""
import json, re, os, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PREF = {"9027": "9027101000", "8485": "8485200000", "7326": "7326200001", "8413": "8413703000"}
LOG = []
def mode(): return open("/tmp/mockmode").read().strip() if os.path.exists("/tmp/mockmode") else "normal"
FLAKY = set()

def answer(u):
    m = mode()
    if "[ЭТАП: АНАЛИЗ]" in u:
        if m == "bad": return "Не могу ответить JSON"
        prod = re.search(r"Описание: (.*)", u).group(1).lower()
        hs = ["8485", "8443"] if "принтер" in prod else ["7326", "7314"] if "клетк" in prod else ["8413"] if "насос" in prod else ["9027", "9026"]
        terms = ["3D-принтер"] if "принтер" in prod else ["птичья клетка"] if "клетк" in prod else ["насос"] if "насос" in prod else ["газоанализатор"]
        return {"summary": "тест", "features": {"function": "тест"}, "product_terms": terms, "keywords_ru": terms + ["прибор"], "keywords_en": ["analyser"], "inn_en": [], "cas": [],
                "headings": [{"code": h, "reason": "тест"} for h in hs], "missing": ["тест"], "ambiguities": []}
    if "[ЭТАП: ТОВАРНАЯ ПОЗИЦИЯ]" in u:
        if m in ("bad", "bad2"): return {"heading": "9999", "confidence": "низкая", "ranking": [{"heading": "9999", "probability": 120}], "term_found": False}
        cands = re.findall(r"^(\d{4}) \| ", u, re.M)
        h = next((c for c in cands if c in PREF), cands[0] if cands else "")
        return {"heading": h, "confidence": "высокая", "ranking": [{"heading": h, "probability": 90, "why": "тест"}], "opi": ["ОПИ 1"], "rules_applied": ["тест"], "rationale": "Тестовое обоснование позиции " + h,
                "rejected": [], "other_headings_to_check": [], "term_found": True, "questions": []}
    if "[ЭТАП: ПОДСУБПОЗИЦИЯ]" in u:
        if m in ("bad", "bad2"): return {"code": "1234567890", "variants": [{"code": "12345", "probability": "много"}]}
        leafs = re.findall(r"^▶ ([\d ]+?)\s{2,}", u, re.M); leafs = [x.replace(" ", "") for x in leafs]
        h = re.search(r"Выбранная товарная позиция: (\d{4})", u).group(1)
        c = PREF.get(h) if PREF.get(h) in leafs else (leafs[0] if leafs else "")
        others = [x for x in leafs if x != c][:2]
        return {"code": c, "confidence": "высокая", "variants": [{"code": c, "probability": 80, "why": "основной"}] + [{"code": o, "probability": 8, "why": "альтернатива"} for o in others],
                "opi": ["ОПИ 1", "ОПИ 6"], "path": ["тест"], "rationale": "Тестовое обоснование подсубпозиции", "questions": ["тест?"]}
    if "[ЭТАП: ИТОГОВАЯ ПРОВЕРКА]" in u:
        if m in ("bad", "bad2"): return {"final_code": "0000000000", "probability": "x"}
        vs = re.findall(r"^(\d{10}) \| (\d+)%", u, re.M)
        critic = "независимый эксперт-инспектор" in u
        c = vs[0][0] if vs else ""
        if critic and os.path.exists("/tmp/mockcritic") and len(vs) > 1: c = vs[1][0]
        return {"final_code": c, "probability": 92 if not critic else 85, "justification": "Итоговое обоснование (тест): ОПИ 1 и 6.", "rules_applied": ["Разъяснения ФТС № 995 — тест"] if "[ФТС-" in u else ["ОПИ 1"],
                "doubts": [], "alternatives": [{"code": v[0], "probability": 5, "why": "если иные признаки"} for v in vs[1:3]], "conflicts": [], "agree_with_analysis": True}
    return {"ok": True, "model": "mock-qwen3.8"}

class H(BaseHTTPRequestHandler):
    def cors(self):
        self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Access-Control-Allow-Headers", "*"); self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
    def do_OPTIONS(self): self.send_response(204); self.cors(); self.end_headers()
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(json.dumps({"models": [{"name": "qwen3.8:27b"}, {"name": "qwen3.8"}], "data": [{"id": "qwen3.8-max"}, {"id": "qwen3.8-flash"}]}).encode())
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        u = body["messages"][-1]["content"]; stage = re.search(r"\[ЭТАП: ([^\]]+)\]", u); stage = stage.group(1) if stage else "test"
        oa = "/chat/completions" in self.path
        rec = {k: body.get(k) for k in ("think", "enable_thinking", "thinking_budget", "reasoning", "chat_template_kwargs", "stream", "response_format", "max_tokens")}
        rec["stage"] = stage; rec["path"] = self.path; rec["sys_has_instr"] = "ИНСТРУКЦИИ ПОЛЬЗОВАТЕЛЯ" in body["messages"][0]["content"]
        open("mock_requests.log", "a").write(json.dumps(rec, ensure_ascii=False) + "\n")
        open("last_" + {"ТОВАРНАЯ ПОЗИЦИЯ": "h", "ПОДСУБПОЗИЦИЯ": "s", "ИТОГОВАЯ ПРОВЕРКА": "f", "АНАЛИЗ": "a"}.get(stage, "t") + ".txt", "w").write(u)
        if mode() == "flaky" and stage not in FLAKY:
            FLAKY.add(stage); self.send_response(503); self.cors(); self.end_headers(); self.wfile.write(b'{"error":"overloaded"}'); return
        a = answer(u); txt = a if isinstance(a, str) else json.dumps(a, ensure_ascii=False)
        think = body.get("think") or body.get("enable_thinking") or (body.get("chat_template_kwargs") or {}).get("enable_thinking")
        slow = mode() == "slow"
        self.send_response(200); self.cors()
        if not body.get("stream"):
            self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(json.dumps({"message": {"content": txt}} if not oa else {"choices": [{"message": {"content": txt}}]}, ensure_ascii=False).encode()); return
        self.send_header("Content-Type", "text/event-stream" if oa else "application/x-ndjson"); self.end_headers()
        def send(content="", reasoning=""):
            if oa: self.wfile.write(("data: " + json.dumps({"choices": [{"delta": {"content": content, "reasoning_content": reasoning}}]}, ensure_ascii=False) + "\n\n").encode())
            else: self.wfile.write((json.dumps({"message": {"content": content, "thinking": reasoning}, "done": False}, ensure_ascii=False) + "\n").encode())
            self.wfile.flush()
        if think:
            for i in range(6 if not slow else 12): send(reasoning="Рассуждаю о товаре… " * 5); time.sleep(0.05 if not slow else 1.0)
        for i in range(0, len(txt), 40): send(content=txt[i:i + 40])
        if oa: self.wfile.write(b"data: [DONE]\n\n")
        else: self.wfile.write(b'{"done":true}\n')

if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 11434), H).serve_forever()
