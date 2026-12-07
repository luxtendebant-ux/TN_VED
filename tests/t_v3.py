import asyncio, os, json, sys, time
from playwright.async_api import async_playwright
URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080/"
RES = []
def rep(name, ok, info=""):
    RES.append((name, bool(ok), str(info)[:300])); print(("OK  " if ok else "FAIL"), name, "|", str(info)[:230], flush=True)
def reqlog():
    return [json.loads(l) for l in open("mock_requests.log")] if os.path.exists("mock_requests.log") else []
def setmode(m): open("/tmp/mockmode", "w").write(m)
QWEN_DS = """()=>{LLM.qwen={mode:'dashscope_intl',base:'http://127.0.0.1:11434/v1',model:'qwen3.8-max',temperature:'',speed:'balanced'};KEYS.qwen='sk-test';LS.set('tnved.llm',LLM);persistKeys();LS.set('tnved.secondary',{id:'',role:'critic'});provHint();}"""
async def run(pg, desc, d="import"):
    await pg.fill("#f-desc", desc)
    if d: await pg.check(f"input[name=dir][value={d}]")
    t = time.time(); await pg.click("#btn-run")
    await pg.wait_for_function("!document.querySelector('#btn-run').disabled", timeout=180000)
    return time.time() - t
async def main():
    setmode("normal")
    for f in ("mock_requests.log", "/tmp/mockcritic"):
        if os.path.exists(f): os.remove(f)
    async with async_playwright() as p:
        prx = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        br = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessRespectPreflightResults"], proxy={"server": prx, "bypass": "localhost,127.0.0.1"} if prx else None)
        ctx = await br.new_context(ignore_https_errors=True, viewport={"width": 1366, "height": 1000})
        await ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append("PAGEERR " + str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        await pg.goto(URL)
        await pg.wait_for_function("BASES.size>=5 && EXTRA.exp && RULES.data", timeout=300000)
        rep("Обязательные правила загружены (995 / INN / примечания)", await pg.evaluate("RULES.data.fts995.length==352 && RULES.data.inn.length>6000 && Object.keys(RULES.data.groups).length==4"), await pg.evaluate("[RULES.data.fts995.length, RULES.data.inn.length]"))
        await pg.evaluate("()=>{indexedDB.deleteDatabase; return DB.clear('cache')}")
        await pg.evaluate(QWEN_DS)
        await pg.fill("#f-desc", "Газоанализатор переносной электронный для определения концентрации метана"); await pg.click("#btn-run"); await pg.wait_for_timeout(400)
        rep("Без направления подбор не запускается", await pg.is_visible("#dir-err"))
        # 1. внешний API (Model Studio, SSE)
        dt = await run(pg, "Газоанализатор переносной электронный для определения концентрации метана в воздухе шахт")
        rows = await pg.locator("table.var tr").count() - 1; top = (await pg.inner_text(".decision .big")).strip()
        rep("Итог: ОДИН код (сомнений нет → без вариантов)", rows == 1 and top == "9027 10 100 0", f"{top}; строк {rows}; {dt:.1f} c")
        prob = await pg.inner_text("table.var td.num b"); rep("Достоверность в %", prob.strip() == "92%", prob)
        freq = await pg.inner_text("table.var tr.top td:nth-child(4)"); rep("Частота использования: доля в импорте РФ по позиции", "импорта РФ по позиции 9027" in freq and "%" in freq, freq.replace("\n", " "))
        rate = await pg.inner_text("table.var td.rate"); rep("Ставка пошлины в правой графе", rate.strip() != "", rate)
        L = reqlog(); an = [r for r in L if r["stage"] == "АНАЛИЗ"][-1]; fi = [r for r in L if r["stage"] == "ИТОГОВАЯ ПРОВЕРКА"][-1]
        rep("Model Studio: поток (stream) + рассуждение выкл. на анализе", an["stream"] and an["enable_thinking"] is False, an)
        rep("Model Studio: рассуждение вкл. на итоговой проверке (budget 16384)", fi["enable_thinking"] is True and fi["thinking_budget"] == 16384 and not fi["response_format"], fi)
        rep("Число запросов к API на подбор — 4", len(L) == 4, [r["stage"] for r in L])
        rep("Результаты поиска свёрнуты («Справочно»)", not await pg.evaluate("$('#res-wrap').open"))
        n0 = len(reqlog()); dt2 = await run(pg, "Газоанализатор переносной электронный для определения концентрации метана в воздухе шахт")
        rep("Повтор запроса — из кэша (без обращения к API)", len(reqlog()) == n0 and dt2 < dt + 0.5, f"{dt2:.1f} c")
        # 2. Разъяснения ФТС № 995
        await pg.evaluate("clearForm()"); await run(pg, "Принтер 3D для аддитивного производства изделий из пластмассы методом послойного наплавления")
        st = await pg.inner_text("#steps"); top = (await pg.inner_text(".decision .big")).strip(); dec = await pg.inner_text(".decision")
        rep("995: найден п. 139 «3D-принтер»", "п. 139" in st, st.split("\n")[1][:160])
        rep("995: код 8485 20 000 0 и ссылка на п. 139", top == "8485 20 000 0" and "П. 139" in dec.upper(), dec.replace("\n", " "))
        rep("995: пункт передан нейросети как обязательное правило", "[ФТС-139]" in open("last_h.txt").read() and "ОБЯЗАТЕЛЬНЫЕ ПРАВИЛА" in open("last_f.txt").read())
        await pg.evaluate("clearForm()"); await run(pg, "Птичья клетка из стальной проволоки с поддоном, для содержания декоративных птиц")
        top = (await pg.inner_text(".decision .big")).strip(); st = await pg.inner_text("#steps")
        rep("995: п. 341 «Птичья клетка» → 7326 20 000 1", "п. 341" in st and top.startswith("7326 20 000"), top)
        rep("Группа 73: примечания переданы как обязательные правила", "Группа 73: примечания" in open("last_h.txt").read())
        # 3. перекрёстная проверка: другой код → снижение, варианты
        open("/tmp/mockcritic", "w").write("1")
        await pg.evaluate("()=>{LLM.ollama={base:'http://127.0.0.1:11434',model:'qwen3.8',temperature:'0.1',numctx:'16384'};LS.set('tnved.llm',LLM);LS.set('tnved.secondary',{id:'ollama',role:'critic'});}")
        await pg.evaluate("clearForm()"); await run(pg, "Газоанализатор стационарный электронный для контроля метана, исполнение 2")
        red = await pg.eval_on_selector_all("#ai-out .alert.red b", "e=>e.map(x=>x.innerText)"); rows = await pg.locator("table.var tr").count() - 1; pr = await pg.inner_text("table.var td.num b")
        rep("Расхождение с доп. нейросетью: красное предупреждение, ≤65%, варианты ≤2", any("другой код" in r for r in red) and int(pr.strip("%")) <= 65 and 2 <= rows <= 3, f"{red[:1]} {pr} строк {rows}")
        os.remove("/tmp/mockcritic")
        await pg.evaluate("()=>{LS.set('tnved.secondary',{id:'',role:'critic'})}")
        # 4. сбои сервиса: 503 → повтор
        setmode("flaky"); await pg.evaluate("clearForm()"); await run(pg, "Газоанализатор портативный для метана и пропана, версия 3")
        top = (await pg.inner_text(".decision .big")).strip(); L = reqlog()
        rep("Сбой 503 → автоматический повтор, результат получен", top == "9027 10 100 0", f"{top}; запросов {len(L)}")
        # 5. некорректные ответы — без аварийного завершения
        setmode("bad2"); await pg.evaluate("clearForm()"); await run(pg, "Газоанализатор лабораторный, вариант для теста ошибок")
        red = await pg.eval_on_selector_all("#ai-out .alert.red b", "e=>e.map(x=>x.innerText)"); has = await pg.locator(".decision .big").count()
        rep("Некорректные ответы: код + красные предупреждения, без ошибки", has == 1 and len(red) >= 1, red[:3])
        setmode("bad"); await pg.evaluate("clearForm()"); await run(pg, "Газоанализатор лабораторный, вариант без JSON")
        red = await pg.eval_on_selector_all("#ai-out .alert.red b", "e=>e.map(x=>x.innerText)"); has = await pg.locator(".decision .big").count()
        rep("Нейросеть не дала JSON: код по поиску + предупреждение", has == 1 and any("без анализа" in r for r in red), red[:2])
        setmode("normal")
        # 6. Ollama (NDJSON-поток)
        await pg.evaluate("()=>{LLM.qwen={mode:'ollama',base:'http://127.0.0.1:11434',model:'qwen3.8:27b',numctx:'32768',speed:'precise'};LS.set('tnved.llm',LLM);}")
        await pg.evaluate("clearForm()"); await run(pg, "Газоанализатор электронный для метана, Ollama-тест")
        top = (await pg.inner_text(".decision .big")).strip(); L = reqlog(); h = [r for r in L if r["stage"] == "ТОВАРНАЯ ПОЗИЦИЯ"][-1]
        rep("Ollama: поток NDJSON, think=true в режиме «максимальная точность»", top == "9027 10 100 0" and h["think"] is True and h["path"] == "/api/chat", h)
        # 7. инструкции пользователя и документы
        await pg.evaluate("showPage('docs')"); await pg.wait_for_timeout(300)
        rep("Документы: список обязательных правил", "приказ ФТС России № 995" in (await pg.inner_text("#d-rules")) and "07.2025" in await pg.inner_text("#d-rules"))
        await pg.fill("#d-instr", "Тестовая инструкция: всегда указывать, какие сведения запросить у поставщика."); await pg.click("#p-docs button:has-text('Сохранить')")
        open("/tmp/t.xml", "w", encoding="utf-8").write('<?xml version="1.0" encoding="utf-8"?><Письмо><Номер>01-11/12345</Номер><Текст>Насосы центробежные для перекачки нефти классифицируются в товарной позиции 8413.</Текст></Письмо>')
        await pg.set_input_files("#d-file", ["/tmp/t.xml"]); await pg.select_option("#d-type", "fts_letter"); await pg.fill("#d-req", "Письмо ФТС России от 01.12.2026 № 01-11/12345 (тест)"); await pg.click("#p-docs button:has-text('Загрузить')"); await pg.wait_for_timeout(1000)
        txt = await pg.evaluate("EXTRA.userDocs.find(d=>d.title=='t')?.chunks[0].text||''"); rep("Загрузка XML", "Номер: 01-11/12345" in txt and "8413" in txt, txt[:80])
        try:
            import docx
            d = docx.Document(); d.add_paragraph("Инструкция: при сомнениях в материале — указывать вариант из чёрных металлов."); d.save("/tmp/instr.docx")
            await pg.set_input_files("#d-file", ["/tmp/instr.docx"]); await pg.select_option("#d-type", "instr"); await pg.fill("#d-req", ""); await pg.click("#p-docs button:has-text('Загрузить')"); await pg.wait_for_timeout(1000)
            rep("Загрузка DOCX как инструкции", await pg.evaluate("EXTRA.userDocs.some(d=>d.type=='instr' && d.chunks[0].text.includes('чёрных металлов'))"))
        except ImportError: rep("Загрузка DOCX как инструкции (python-docx нет)", True, "пропущено")
        await pg.reload(); await pg.wait_for_function("BASES.size>=5 && RULES.data", timeout=300000)
        rep("Инструкции и документы сохраняются после перезагрузки", await pg.evaluate("LS.get('tnved.instr','').includes('Тестовая') && EXTRA.userDocs.length>=1"))
        await pg.evaluate("showPage('classify')"); await pg.evaluate("clearForm()"); await run(pg, "Насос центробежный электрический для перекачки нефти, тест инструкции")
        L = reqlog(); rep("Инструкции пользователя — во всех запросах к нейросети", all(r["sys_has_instr"] for r in L[-4:]), [r["sys_has_instr"] for r in L[-4:]])
        rep("Письмо (XML) найдено и передано на итоговую проверку", "01-11/12345" in open("last_f.txt").read())
        # 8. окно Qwen3.8
        await pg.evaluate("showPage('llm')"); await pg.wait_for_timeout(300)
        await pg.select_option("#lc-qwen [data-k=mode]", "openrouter"); await pg.wait_for_timeout(300)
        rep("Окно Qwen3.8: шаблон OpenRouter", await pg.input_value("#lc-qwen [data-k=base]") == "https://openrouter.ai/api/v1" and await pg.input_value("#lc-qwen [data-k=model]") == "qwen/qwen3.8-max")
        await pg.select_option("#lc-qwen [data-k=mode]", "dashscope_intl"); await pg.wait_for_timeout(300)
        rep("Окно Qwen3.8: шаблон Model Studio + поле ключа + выбор скорости", "dashscope-intl" in await pg.input_value("#lc-qwen [data-k=base]") and await pg.locator("#lc-qwen [data-k=key]").count() == 1 and await pg.locator("#lc-qwen [data-k=speed]").count() == 1)
        await pg.fill("#lc-qwen [data-k=base]", "http://127.0.0.1:11434/v1"); await pg.fill("#lc-qwen [data-k=key]", "sk-test")
        await pg.click("#lc-qwen button:has-text('Проверить соединение')"); await pg.wait_for_timeout(1500)
        rep("Проверка соединения (с временем ответа)", "работает" in (await pg.inner_text("#lt-qwen")).lower(), await pg.inner_text("#lt-qwen"))
        await pg.evaluate("showPage('classify')"); await pg.evaluate("clearForm()"); await run(pg, "Газоанализатор электронный для метана, отчёт")
        await pg.click("text=Копировать"); await pg.wait_for_timeout(300); clip = await pg.evaluate("navigator.clipboard.readText()")
        rep("Отчёт .md: итоговый код, достоверность, частота", "Итоговый код" in clip and "Частота использования" in clip, clip[:100])
        await pg.evaluate("showPage('history')"); await pg.wait_for_timeout(400); rep("Журнал работает", "9027" in await pg.inner_text("#h-list"))
        real = [e for e in errs if "11434" not in e and "Failed to load resource" not in e]
        rep("Ошибки JavaScript", not real, real[:5])
        await br.close()
    print(f"\nИТОГО: {sum(1 for r in RES if r[1])}/{len(RES)}")
asyncio.run(main())
