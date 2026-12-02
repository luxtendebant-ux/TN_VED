import asyncio,sys,time,json
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg=await (await br.new_context()).new_page()
        await pg.goto("http://localhost:8765/index.html"); await pg.wait_for_function("document.querySelector('#tb-status').textContent.includes('eec')", timeout=180000)
        await pg.evaluate("""()=>{LLM.lmstudio={base:'http://127.0.0.1:8080/v1',model:'qwen2.5-3b',temperature:'0.1',useProxy:false};LS.set('tnved.llm',LLM);LS.set('tnved.timeout',2400);fillProviders();document.querySelector('#f-provider').value='lmstudio';provHint();}""")
        await pg.fill("#f-max","6000"); await pg.uncheck("#f-critic")
        await pg.fill("#f-desc",sys.argv[1]); t=time.time(); await pg.click("#btn-run")
        await pg.wait_for_function("!document.querySelector('#btn-run').disabled", timeout=7200000)
        print(round(time.time()-t),"s"); print((await pg.inner_text("#steps")).replace("\n"," | "))
        txt=await pg.inner_text("#ai-out"); print(txt[:3000])
        await pg.screenshot(path="/home/claude/test/real_ai.png", full_page=True)
        await br.close()
asyncio.run(main())
