import json, re
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def cors(self):
        self.send_header("Access-Control-Allow-Origin","*"); self.send_header("Access-Control-Allow-Headers","*"); self.send_header("Access-Control-Allow-Methods","GET,POST,OPTIONS")
    def do_OPTIONS(self): self.send_response(204); self.cors(); self.end_headers()
    def do_GET(self):
        self.send_response(200); self.cors(); self.send_header("Content-Type","application/json"); self.end_headers()
        self.wfile.write(json.dumps({"models":[{"name":"qwen3:14b"},{"name":"qwen2.5:7b"}]}).encode())
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        u=body["messages"][-1]["content"]
        if "Кандидаты из справочника" in u:
            codes=re.findall(r"^(\d{10}) \|",u,re.M)
            code="9027101000" if "9027101000" in codes else (codes[0] if codes else "")
            ans={"code":code,"confidence":"средняя","opi":["ОПИ 1","ОПИ 6"],"path":["Раздел XVIII","Группа 90","9027","9027 10"],"rationale":"Тест: электронный газоанализатор — субпозиция 9027 10, подсубпозиция «электронные».","alternatives":[{"code":"9027109000","why_not":"прибор электронный"},{"code":"9026808000","why_not":"не измерение давления/расхода"}],"questions":["Стационарный или переносной?"],"risks":["Возможна позиция 9031 при функции контроля"],"check":["Примечания к группе 90"],"expand_headings":[]}
            self.server.calls.append(("s2",len(codes)))
        else:
            ans={"summary":"Переносной электронный газоанализатор","features":{"material":"","function":"анализ газов","principle":"электрохимический","state":"готовое изделие"},"keywords_ru":["газоанализатор","анализ газов","дымоанализатор"],"keywords_en":["gas analysis apparatus","gas analyser"],"headings":[{"code":"9027","reason":"приборы для физ./хим. анализа, газоанализаторы"},{"code":"9026","reason":"конкурирующая"}],"missing":["диапазон"]}
            self.server.calls.append(("s1",0))
        self.send_response(200); self.cors(); self.send_header("Content-Type","application/json"); self.end_headers()
        self.wfile.write(json.dumps({"message":{"role":"assistant","content":json.dumps(ans,ensure_ascii=False)}}).encode())
    def log_message(self,*a): pass
s=HTTPServer(("127.0.0.1",11434),H); s.calls=[]; s.serve_forever()
