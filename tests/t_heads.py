import asyncio, json
from playwright.async_api import async_playwright
G=json.load(open('/home/claude/tnved-tool/tests/goods40.json'))
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg=await (await br.new_context()).new_page(); fails=[]
        pg.on("requestfailed", lambda r: fails.append(r.url[:90]+" "+str(r.failure)))
        await pg.goto("http://localhost:8765/index.html"); await pg.wait_for_function("document.querySelector('#tb-status').textContent.includes('eec')", timeout=180000)
        ok=0; res=[]
        for q,exp in G:
            r=await pg.evaluate("q=>{const R=retrieve({text:q,date:todayISO(),limit:150});const H=candidateHeadings(R,null,{ru:true});const t=headingTree(H[0]||'0000',{ru:true},todayISO());return {H, n:t.codes.length}}", q)
            hit=exp[:4] in r['H']; ok+=hit; res.append((exp[:4],hit,r['H']))
        print(f"верная товарная позиция среди кандидатов (только поиск, без нейросети): {ok}/40")
        for x in res:
            if not x[1]: print(x)
        print("failed requests:",fails[:5])
        await br.close()
asyncio.run(main())
