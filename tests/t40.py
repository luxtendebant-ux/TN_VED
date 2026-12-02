import asyncio, json, csv
from playwright.async_api import async_playwright
G=json.load(open('/home/claude/tnved-tool/tests/goods40.json'))
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg=await (await br.new_context()).new_page()
        await pg.goto("http://localhost:8765/index.html"); await pg.wait_for_function("document.querySelector('#tb-status').textContent.includes('eec')", timeout=180000)
        rows=[]
        for i,(q,exp) in enumerate(G,1):
            r=await pg.evaluate("""q=>{const R=retrieve({text:q,date:todayISO(),limit:150});const L=R.ru.filter(x=>x.code.length===10);
              return {top:L.slice(0,5).map(x=>[x.code,(ruContext(x.code).names[0]||'').replace(/^(?:[-–]\\s*)+/,'').slice(0,70)]), all:L.slice(0,150).map(x=>x.code)}}""", q)
            codes=[c for c,_ in r['top']]
            rank=next((k+1 for k,c in enumerate(r['all']) if c.startswith(exp)),None)
            rows.append(dict(n=i,desc=q,exp=exp,top1=codes[0] if codes else '',top1name=r['top'][0][1] if codes else '',ok1=bool(codes and codes[0].startswith(exp)),ok5=any(c.startswith(exp) for c in codes),rank=rank))
        await br.close()
    json.dump(rows,open('/home/claude/test/r40.json','w'),ensure_ascii=False,indent=1)
    t1=sum(r['ok1'] for r in rows); t5=sum(r['ok5'] for r in rows); tc=sum(r['rank'] is not None for r in rows)
    print(f"top1 {t1}/40  top5 {t5}/40  в кандидатах(150) {tc}/40")
    for r in rows:
        if not r['ok5']: print(r['n'],r['exp'],'rank',r['rank'],'| top1',r['top1'],r['top1name'],'|',r['desc'][:60])
asyncio.run(main())
