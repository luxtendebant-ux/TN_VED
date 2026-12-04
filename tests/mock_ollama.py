import json, re
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def cors(self):
        self.send_header("Access-Control-Allow-Origin","*"); self.send_header("Access-Control-Allow-Headers","*"); self.send_header("Access-Control-Allow-Methods","GET,POST,OPTIONS")
    def do_OPTIONS(self): self.send_response(204); self.cors(); self.end_headers()
    def do_GET(self):
        self.send_response(200); self.cors(); self.send_header("Content-Type","application/json"); self.end_headers()
        self.wfile.write(json.dumps({"models":[{"name":"qwen3.8:27b"},{"name":"qwen3.8"}]}).encode())
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        u=body["messages"][-1]["content"]
        if "[ЭТАП: ТОВАРНАЯ ПОЗИЦИЯ]" in u:
            hs=re.findall(r"^(\d{4}) \|",u,re.M); h="9027" if "9027" in hs else (hs[0] if hs else "")
            ans={"heading":h,"confidence":"средняя","opi":["ОПИ 1"],"notes_applied":["прим. к группе 90 — тест"],"rationale":"Тест: приборы для физического или химического анализа.","rejected":[{"heading":"9026","why":"не измерение расхода/давления"}],"other_headings_to_check":[],"questions":["Стационарный или переносной?"],"ranking":[{"heading":h,"probability":85,"why":"тест"},{"heading":"9026","probability":10,"why":"тест"}],"explanations_used":["Пояснения к 9027 — тест"],"term_found":True}
        elif "[ЭТАП: ПОДСУБПОЗИЦИЯ]" in u:
            cs=[c.replace(" ","") for c in re.findall(r"^▶ ([\d ]{10,13}\d)",u,re.M)]
            code="9027101000" if "9027101000" in cs else (cs[0] if cs else "")
            ans={"code":code,"confidence":"средняя","opi":["ОПИ 6"],"path":["9027","– газо- или дымоанализаторы","– – электронные"],"rationale":"Тест: электронный газоанализатор.","siblings_rejected":[{"code":"9027109000","why":"прибор электронный"}],"questions":[],"risks":["Возможна позиция 9031"],"variants":[{"code":code,"probability":75,"why":"электронный"},{"code":"9027109000","probability":15,"why":"если не электронный"},{"code":"9027500000","probability":5,"why":"оптическое излучение"}]}
            self.server.trees.append(len(cs))
        elif "[ЭТАП: ДОКУМЕНТЫ]" in u:
            vs=re.findall(r"^(\d{10}) \| (\d+)%",u,re.M)
            ans={"variants":[{"code":c,"probability":int(p)+(5 if i==0 else 0),"basis":["[Д1] тест — подтверждает"] if i==0 else []} for i,(c,p) in enumerate(vs)],"findings":[{"ref":"[Д1]","requisites":"Рек. ЕЭК № 21","finding":"ОПИ 1 применено верно (тест)","effect":"подтверждает"}],"conflicts":[],"product_mentioned":False}
            self.server.docs.append(len(vs))
        elif "[ЭТАП: ПРОВЕРКА]" in u:
            ans={"agree":True,"proposed_code":"","issues":["Замечаний нет (тест)"],"risk_level":"низкий"}
        else:
            ans={"summary":"Переносной электронный газоанализатор","features":{"material":"","function":"анализ газов","principle":"электрохимический","processing":"","completeness":"готовое изделие","other":""},"product_terms":["газоанализатор"],"ambiguities":["тест"],"keywords_ru":["газоанализатор","анализ газов","дымоанализатор"],"keywords_en":["gas analysis apparatus","gas analyser"],"headings":[{"code":"9027","reason":"приборы для анализа"},{"code":"9026","reason":"конкурирующая"}],"missing":["диапазон"]}
        import os
        if os.path.exists("/tmp/mockmode") and open("/tmp/mockmode").read().strip() in ("bad","bad2"):
            if "[ЭТАП: ТОВАРНАЯ ПОЗИЦИЯ]" in u: ans={"heading":"9999","confidence":"низкая","ranking":[{"heading":"9999","probability":120}],"term_found":False}
            elif "[ЭТАП: ПОДСУБПОЗИЦИЯ]" in u: ans={"code":"1234567890","variants":[{"code":"12345","probability":"много"}]}
            elif "[ЭТАП: ДОКУМЕНТЫ]" in u: ans={"variants":"нет"}
            elif "[ЭТАП: ПРОВЕРКА]" in u: ans={"agree":False,"proposed_code":"0000000000","issues":["тест"]}
            elif "[ЭТАП: АНАЛИЗ]" in u and open("/tmp/mockmode").read().strip()=="bad":
                self.send_response(200); self.cors(); self.send_header("Content-Type","application/json"); self.end_headers()
                self.wfile.write(json.dumps({"message":{"role":"assistant","content":"Не могу ответить JSON"}}).encode()); return
        open("mock_prompts.log","a").write(u[:200].replace("\n"," ")+" ... len="+str(len(u))+"\n"); open("last_"+("h" if "ТОВАРНАЯ" in u[:40] else "s" if "ПОДСУБ" in u[:40] else "c" if "ПРОВЕРКА" in u[:40] else "d" if "ДОКУМЕНТЫ" in u[:40] else "a")+".txt","w").write(u)
        self.send_response(200); self.cors(); self.send_header("Content-Type","application/json"); self.end_headers()
        self.wfile.write(json.dumps({"message":{"role":"assistant","content":json.dumps(ans,ensure_ascii=False)}}).encode())
    def log_message(self,*a): pass
s=HTTPServer(("127.0.0.1",11434),H); s.trees=[]; s.docs=[]; s.serve_forever()
