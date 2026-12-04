import asyncio, os, json, sys, time
from playwright.async_api import async_playwright
URL=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:8080/"
RES=[]
def rep(name, ok, info=""):
    RES.append((name, bool(ok), str(info)[:300])); print(("OK  " if ok else "FAIL"), name, "|", str(info)[:220], flush=True)
QWEN="""()=>{LLM.qwen={mode:'ollama',base:'http://127.0.0.1:11434',model:'qwen3.8:27b',temperature:'0.2',numctx:'32768',think:true};LS.set('tnved.llm',LLM);LS.set('tnved.secondary',{id:'',role:'critic'});provHint();}"""
async def run(pg, desc, d):
    await pg.fill("#f-desc", desc)
    if d: await pg.check(f"input[name=dir][value={d}]")
    await pg.click("#btn-run")
    await pg.wait_for_function("!document.querySelector('#btn-run').disabled", timeout=120000)
async def main():
    async with async_playwright() as p:
        prx=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        br=await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox","--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessRespectPreflightResults"], proxy={"server":prx,"bypass":"localhost,127.0.0.1"} if prx else None)
        ctx=await br.new_context(ignore_https_errors=True, viewport={"width":1366,"height":1000}, accept_downloads=True)
        await ctx.grant_permissions(["clipboard-read","clipboard-write"])
        pg=await ctx.new_page(); errs=[]
        pg.on("pageerror", lambda e: errs.append("PAGEERR "+str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type=="error" else None)
        await pg.goto(URL)
        await pg.wait_for_function("BASES.size>=5 && EXTRA.exp && EXTRA.docs", timeout=300000)
        rep("Загрузка баз и доп. данных", True, await pg.evaluate("[BASES.size, !!EXTRA.exp, !!EXTRA.docs, !!EXTRA.psnIndex, !!EXTRA.stats]"))
        rep("Направление: по умолчанию не выбрано", await pg.evaluate("!document.querySelector('input[name=dir]:checked')"))
        await pg.evaluate(QWEN)
        await pg.fill("#f-desc","Газоанализатор переносной электронный для определения концентрации метана в воздухе"); await pg.click("#btn-run"); await pg.wait_for_timeout(500)
        rep("Без направления подбор не запускается (красное сообщение)", await pg.is_visible("#dir-err") and await pg.evaluate("document.querySelector('#steps').classList.contains('hidden')"), await pg.inner_text("#dir-err"))
        hint=await pg.inner_text("#prov-hint"); rep("Боковая панель: основная Qwen3.8 и дополнительная", "Qwen3.8" in hint and "Дополнительная" in hint, hint.replace("\n"," | "))
        # импорт
        await run(pg, "Газоанализатор переносной электронный для определения концентрации метана в воздухе", "import")
        out=await pg.inner_text("#ai-out"); rows=await pg.locator("table.var tr").count()-1
        rep("Импорт: таблица вариантов (1–5 кодов)", 1<=rows<=5, rows)
        top=await pg.inner_text(".decision .big"); rep("Основной код 9027 10 100 0", top.strip()=="9027 10 100 0", top)
        probs=await pg.eval_on_selector_all("table.var td.num b","e=>e.map(x=>parseInt(x.innerText))"); rep("Вероятности в %, сумма ≤ 100", probs and sum(probs)<=100, probs)
        rates=await pg.eval_on_selector_all("table.var td.rate","e=>e.map(x=>x.innerText.slice(0,40))"); rep("Ставка ввозной пошлины в правой графе", all(r and r!="—" for r in rates), rates)
        hdr=await pg.eval_on_selector_all("table.var th","e=>e.map(x=>x.innerText)"); rep("Графы: статистика импорта, ставка ЕТТ справа", "Импорт" in hdr[-2] and "ЕТТ" in hdr[-1], hdr[-2:])
        keys=await pg.evaluate("LAST.res.variants.slice().sort((a,b)=>(b.rate.key)-(a.rate.key)||b.p-a.p).map(v=>v.code)"); shown=await pg.eval_on_selector_all("table.var td .code","e=>e.map(x=>x.innerText.replace(/ /g,''))")
        rep("Сортировка по ставке (от высокой к низкой) по умолчанию", keys==shown, shown)
        await pg.click("text=по вероятности"); shown2=await pg.eval_on_selector_all("table.var td .code","e=>e.map(x=>x.innerText.replace(/ /g,''))"); pr2=await pg.eval_on_selector_all("table.var td.num b","e=>e.map(x=>parseInt(x.innerText))")
        rep("Переключение сортировки по вероятности", pr2==sorted(pr2,reverse=True), pr2); await pg.click("text=по ставке пошлины")
        st=await pg.inner_text("#steps"); rep("Порядок этапов: номенклатура → документы → база", st.index("товарная позиция")<st.index("Официальные документы")<st.index("База:"), st.replace("\n"," | ")[:300])
        lh=open("last_h.txt",encoding="utf-8").read(); rep("Qwen3.8: в запросе позиции — Пояснения ЕЭК", "Пояснения к позиции 9027" in lh, len(lh))
        ld=os.path.exists("last_d.txt") and open("last_d.txt",encoding="utf-8").read() or ""; rep("Этап «Документы»: фрагменты официальных документов переданы", "[Д1]" in ld and "Рекомендация" in ld, ld[:120].replace("\n"," "))
        ls=open("last_s.txt",encoding="utf-8").read(); rep("Ставки пошлин не передаются нейросети", "пошлина:" not in ls)
        rep("Раздел «Официальные документы» в заключении", "Официальные документы" in out and "подтверждает" in out)
        await pg.click("text=Копировать"); await pg.wait_for_timeout(300); clip=await pg.evaluate("navigator.clipboard.readText()")
        rep("Отчёт .md: варианты, ставки, направление", "Варианты кода" in clip and "Ввозная пошлина" in clip and "импорт" in clip, clip[:80])
        # экспорт
        await pg.evaluate("clearForm()"); await run(pg, "Газоанализатор переносной электронный для определения концентрации метана в воздухе", "export")
        hdr=await pg.eval_on_selector_all("table.var th","e=>e.map(x=>x.innerText)"); rates=await pg.eval_on_selector_all("table.var td.rate","e=>e.map(x=>x.innerText)")
        rep("Экспорт: графа «Вывозная пошлина (ПП № 2068)»", "2068" in hdr[-1] and "Экспорт" in hdr[-2], hdr[-2:])
        rep("Экспорт: код вне перечня → 0", all(r.startswith("0") for r in rates), rates[:2])
        e1=await pg.evaluate("exportRate('4403248000')"); rep("Ставка вывоза из ПП № 2068 (4403 24 800 0)", "80" in e1["text"] and "евро" in e1["text"], e1["text"])
        e2=await pg.evaluate("exportRate('4407119400')"); rep("Вывоз: позиция «из» / по характеристикам", e2.get("conditional"), e2["text"][:120])
        # недоступная Qwen без резерва
        await pg.evaluate("()=>{LLM.qwen.base='http://127.0.0.1:9';LS.set('tnved.llm',LLM);}")
        await run(pg, "Насос центробежный электрический для перекачки нефти", "import")
        red=await pg.eval_on_selector_all("#ai-out .alert.red b","e=>e.map(x=>x.innerText)"); rows=await pg.locator("table.var tr").count()-1
        rep("Qwen3.8 недоступна: красное предупреждение + варианты (без ошибки)", red and rows>=1 and "%" in await pg.inner_text("table.var"), red[:2])
        # резерв: дополнительная нейросеть (Ollama-mock)
        await pg.evaluate("()=>{LLM.ollama={base:'http://127.0.0.1:11434',model:'qwen3.8',temperature:'0.1',numctx:'16384'};LS.set('tnved.llm',LLM);LS.set('tnved.secondary',{id:'ollama',role:'both'});provHint();}")
        await run(pg, "Газоанализатор переносной электронный для определения концентрации метана в воздухе", "import")
        red=await pg.eval_on_selector_all("#ai-out .alert.red b","e=>e.map(x=>x.innerText)"); top=await pg.inner_text(".decision .big")
        rep("Резерв: анализ выполнила дополнительная нейросеть", top.strip()=="9027 10 100 0" and any("дополнительная" in r for r in red), red[:1])
        # перекрёстная проверка дополнительной нейросетью
        await pg.evaluate("()=>{LLM.qwen.base='http://127.0.0.1:11434';LS.set('tnved.llm',LLM);LS.set('tnved.secondary',{id:'ollama',role:'critic'});}")
        await run(pg, "Газоанализатор переносной электронный для определения концентрации метана в воздухе", "import")
        rep("Перекрёстная проверка выполнена дополнительной нейросетью", await pg.evaluate("LAST.res.critic && LAST.res.critic.by==='ollama'"), await pg.evaluate("LAST.res.critic?.by"))
        # непонятный товар: красное «наименование не найдено»/низкая вероятность
        await pg.evaluate("()=>{LS.set('tnved.secondary',{id:'',role:'critic'})}")
        # документы
        await pg.evaluate("showPage('docs')"); await pg.wait_for_timeout(300)
        rep("Вкладка «Документы»: встроенный документ ЕЭК в анализе", "используется" in (await pg.inner_text("#d-list")).lower())
        rtf="/home/claude/tnved-tool/docs_src/ОПИ_и_Пояснения_к_ОПИ_Рек_ЕЭК_21_2017.rtf"
        await pg.set_input_files("#d-file",[rtf]); await pg.select_option("#d-type","fts_letter"); await pg.click("#p-docs button:has-text('Загрузить')"); await pg.wait_for_timeout(800)
        rep("Без реквизитов официальный документ не принимается", "реквизиты" in (await pg.inner_text("#toast")).lower())
        await pg.fill("#d-req","Тест: письмо ФТС России от 01.12.2026 № 00-00/00000"); await pg.fill("#d-issuer","ФТС России"); await pg.click("#p-docs button:has-text('Загрузить')"); await pg.wait_for_timeout(3000)
        n=await pg.evaluate("EXTRA.userDocs.length"); txt=await pg.evaluate("EXTRA.userDocs[0]?.chunks.map(c=>c.text).join(' ')||''")
        rep("Загрузка RTF (разбор в браузере, кириллица)", n==1 and "Классификация товаров" in txt and "ПРАВИЛО" in txt.upper(), txt[:80])
        open("/tmp/art.txt","w",encoding="utf-8").write("Статья консультанта: газоанализаторы классифицируются в 9027. "*5)
        await pg.set_input_files("#d-file",["/tmp/art.txt"]); await pg.select_option("#d-type","other"); await pg.click("#p-docs button:has-text('Загрузить')"); await pg.wait_for_timeout(800)
        rep("Неофициальный документ исключён из анализа", await pg.evaluate("docsForAnalysis().every(d=>d.official)") and "исключён" in (await pg.inner_text("#d-list")).lower())
        pg.once("dialog", lambda d: asyncio.ensure_future(d.accept())); await pg.evaluate("deleteDoc(EXTRA.userDocs[1].id)"); await pg.wait_for_timeout(500)
        rep("Удаление документа", await pg.evaluate("EXTRA.userDocs.length")==1)
        await pg.reload(); await pg.wait_for_function("BASES.size>=5 && EXTRA.exp", timeout=300000)
        rep("Документы сохраняются в браузере (IndexedDB)", await pg.evaluate("EXTRA.userDocs.length")==1)
        # нейросети
        await pg.evaluate("showPage('llm')"); await pg.wait_for_timeout(300)
        rep("Вкладка «Нейросети»: карточка Qwen3.8", await pg.locator("#lc-qwen").count()==1 and "qwen3.8:27b" in await pg.input_value("#lc-qwen [data-k=model]"))
        await pg.click("#lc-qwen button:has-text('Проверить соединение')"); await pg.wait_for_timeout(1500); rep("Проверка соединения Qwen3.8 (mock)", "работает" in (await pg.inner_text("#lt-qwen")).lower(), await pg.inner_text("#lt-qwen"))
        await pg.select_option("#sec-id","anthropic"); await pg.wait_for_timeout(200); rep("Окно дополнительной нейросети", await pg.locator("#lc-anthropic").count()==1)
        await pg.select_option("#lc-qwen [data-k=mode]","openai"); await pg.wait_for_timeout(300)
        rep("Qwen3.8: режим OpenAI-совместимого сервера", await pg.evaluate("ptype('qwen')")=="openai" and await pg.locator("#lc-qwen [data-k=key]").count()==1)
        await pg.select_option("#lc-qwen [data-k=mode]","ollama")
        await pg.evaluate("showPage('history')"); await pg.wait_for_timeout(500); rep("Журнал: направление и варианты", "импорт" in await pg.inner_text("#h-list"))
        async with pg.expect_download() as d: await pg.click("text=Выгрузить CSV")
        rep("Выгрузка журнала CSV", (await d.value).suggested_filename.endswith(".csv"))
        await pg.click("#h-list a:has-text('Повторить') >> nth=0"); await pg.wait_for_timeout(300)
        rep("Повтор из журнала восстанавливает направление", await pg.evaluate("!!document.querySelector('input[name=dir]:checked')"))
        real=[e for e in errs if "11434" not in e and "127.0.0.1:9" not in e and "401" not in e and "CORS" not in e and "ERR_FAILED" not in e and "UNSAFE_PORT" not in e and "ERR_CONNECTION_REFUSED" not in e]
        rep("Ошибки JavaScript в консоли", not real, real[:5])
        await br.close()
    json.dump(RES, open("/home/claude/test/v2_results.json","w"), ensure_ascii=False, indent=1)
    print(f"\nИТОГО: {sum(1 for r in RES if r[1])}/{len(RES)}")
asyncio.run(main())
