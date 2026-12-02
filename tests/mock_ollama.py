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
        if "[ЭТАП: ТОВАРНАЯ ПОЗИЦИЯ]" in u:
            hs=re.findall(r"^(\d{4}) \|",u,re.M); h="9027" if "9027" in hs else (hs[0] if hs else "")
            ans={"heading":h,"confidence":"средняя","opi":["ОПИ 1"],"notes_applied":["прим. к группе 90 — тест"],"rationale":"Тест: приборы для физического или химического анализа.","rejected":[{"heading":"9026","why":"не измерение расхода/давления"}],"other_headings_to_check":[],"questions":["Стационарный или переносной?"]}
        elif "[ЭТАП: ПОДСУБПОЗИЦИЯ]" in u:
            cs=[c.replace(" ","") for c in re.findall(r"^▶ ([\d ]{10,13}\d)",u,re.M)]
            code="9027101000" if "9027101000" in cs else (cs[0] if cs else "")
            ans={"code":code,"confidence":"средняя","opi":["ОПИ 6"],"path":["9027","– газо- или дымоанализаторы","– – электронные"],"rationale":"Тест: электронный газоанализатор.","siblings_rejected":[{"code":"9027109000","why":"прибор электронный"}],"questions":[],"risks":["Возможна позиция 9031"],"check":["Примечания к группе 90"]}
            self.server.trees.append(len(cs))
        elif "[ЭТАП: ПРОВЕРКА]" in u:
            ans={"agree":True,"proposed_code":"","issues":["Замечаний нет (тест)"],"risk_level":"низкий"}
        else:
            ans={"summary":"Переносной электронный газоанализатор","features":{"material":"","function":"анализ газов","principle":"электрохимический","processing":"","completeness":"готовое изделие","other":""},"keywords_ru":["газоанализатор","анализ газов","дымоанализатор"],"keywords_en":["gas analysis apparatus","gas analyser"],"headings":[{"code":"9027","reason":"приборы для анализа"},{"code":"9026","reason":"конкурирующая"}],"missing":["диапазон"]}
        open("mock_prompts.log","a").write(u[:200].replace("\n"," ")+" ... len="+str(len(u))+"\n"); open("last_"+("h" if "ТОВАРНАЯ" in u[:40] else "s" if "ПОДСУБ" in u[:40] else "c" if "ПРОВЕРКА" in u[:40] else "a")+".txt","w").write(u)
        self.send_response(200); self.cors(); self.send_header("Content-Type","application/json"); self.end_headers()
        self.wfile.write(json.dumps({"message":{"role":"assistant","content":json.dumps(ans,ensure_ascii=False)}}).encode())
    def log_message(self,*a): pass
s=HTTPServer(("127.0.0.1",11434),H); s.trees=[]; s.serve_forever()
