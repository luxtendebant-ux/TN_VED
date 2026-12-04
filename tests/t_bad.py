import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox","--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessRespectPreflightResults"])
        pg=await (await br.new_context(viewport={"width":1366,"height":1000})).new_page(); errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto("http://127.0.0.1:8080/"); await pg.wait_for_function("BASES.size>=5 && EXTRA.exp", timeout=300000)
        await pg.evaluate("()=>{LLM.qwen={mode:'ollama',base:'http://127.0.0.1:11434',model:'qwen3.8:27b',temperature:'0.2',numctx:'32768',think:true};LS.set('tnved.llm',LLM);LS.set('tnved.secondary',{id:'',role:'critic'});}")
        await pg.fill("#f-desc","Газоанализатор переносной электронный для определения концентрации метана в воздухе"); await pg.check("input[name=dir][value=export]")
        await pg.click("#btn-run"); await pg.wait_for_function("!document.querySelector('#btn-run').disabled", timeout=120000)
        print((await pg.inner_text("#steps")).replace("\n"," | "))
        print([x for x in await pg.eval_on_selector_all("#ai-out .alert.red b","e=>e.map(x=>x.innerText)")])
        print(await pg.eval_on_selector_all("table.var tr","e=>e.map(x=>x.innerText.replace(/\\s+/g,' ').slice(0,120))"))
        print("ERRS",errs)
        await pg.screenshot(path="/tmp/s2.png", full_page=False)
        await br.close()
asyncio.run(main())
