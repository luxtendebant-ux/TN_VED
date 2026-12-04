#!/usr/bin/env python3
"""
Пояснения к ТН ВЭД ЕАЭС (официальные PDF портала ЕЭК: https://eec.eaeunion.org/comission/department/catr/psn/)
→ data/psn/NN.json: общие положения группы и пояснения к каждой товарной позиции.
Пояснения применяются согласно Рекомендации Коллегии ЕЭК от 07.11.2017 № 21 с последующими изменениями.
Запуск: python scripts/build_psn.py [--pdf-dir psn_pdf] [--out data] [--no-download]
"""
import argparse, datetime as dt, json, os, re, subprocess, sys, urllib.request

URL = "https://eec.eaeunion.org/upload/files/catr/psn/{f}"


def download(d):
    os.makedirs(d, exist_ok=True)
    for g in ["%02d" % i for i in range(1, 98) if i != 77]:
        p = os.path.join(d, f"psn{g}.pdf")
        if os.path.exists(p) and subprocess.run(["pdfinfo", p], capture_output=True).returncode == 0: continue
        for _ in range(4):
            try:
                data = urllib.request.urlopen(urllib.request.Request(URL.format(f=f"psn{g}.pdf"), headers={"User-Agent": "Mozilla/5.0"}), timeout=600).read()
                open(p, "wb").write(data); break
            except Exception as e:
                print("повтор", g, e, file=sys.stderr)


def parse_pdf(p, grp):
    """Начало пояснений к позиции в PDF ЕЭК: строка «Раздел …», затем код позиции отдельной строкой, затем «Группа NN»."""
    raw = [l.strip() for l in subprocess.run(["pdftotext", p, "-"], capture_output=True, text=True).stdout.splitlines()]
    ne, blank, prev_blank = [], set(), True
    for l in raw:
        if not l: prev_blank = True; continue
        if prev_blank: blank.add(len(ne))
        ne.append(l); prev_blank = False
    heads, cur, buf, general = {}, None, [], []
    i = 0
    while i < len(ne):
        s = ne[i]
        m1 = re.match(r"^(\d{4})\s+([А-ЯЁA-Z«\"].*)$", s)
        if m1 and m1.group(1).startswith(grp) and m1.group(1) > (cur or ""):   # «0101 Лошади, ослы…» — код и текст в одной строке
            if cur: heads[cur] = heads.get(cur, "") + "\n".join(buf)
            cur, buf = m1.group(1), [s]; i += 1; continue
        if re.fullmatch(r"\d{4}", s) and s.startswith(grp) and s >= (cur or ""):
            k = i + 1
            while k < len(ne) and (re.fullmatch(r"Группа\s+\d{2}", ne[k]) or ne[k].startswith("Раздел ") or re.fullmatch(r"\d{1,4}", ne[k])): k += 1
            if k < len(ne) and re.match(r"^[А-ЯЁA-Z]", ne[k]):
                if s != cur:
                    if cur: heads[cur] = heads.get(cur, "") + "\n".join(buf)
                    cur, buf = s, [s]
                i += 1; continue
        if re.fullmatch(r"\d{1,4}", s) or s.startswith("Раздел ") or re.fullmatch(r"Группа\s+\d{2}", s):
            i += 1; continue   # колонтитулы и номера страниц
        (buf if cur else general).append(s)
        i += 1
    if cur: heads[cur] = heads.get(cur, "") + "\n".join(buf)
    j = lambda x: re.sub(r"(?<![.:;])\n(?=[а-яёa-z(«\"0-9–-])", " ", x).strip()
    return j("\n".join(general)), {k: j(v) for k, v in heads.items()}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--pdf-dir", default="psn_pdf"); ap.add_argument("--out", default="data"); ap.add_argument("--no-download", action="store_true")
    a = ap.parse_args()
    if not a.no_download: download(a.pdf_dir)
    od = os.path.join(a.out, "psn"); os.makedirs(od, exist_ok=True)
    index, total = {}, 0
    for f in sorted(os.listdir(a.pdf_dir)):
        m = re.match(r"psn(\d{2})\.pdf$", f)
        if not m: continue
        g = m.group(1)
        general, heads = parse_pdf(os.path.join(a.pdf_dir, f), g)
        obj = {"format": "tnved-psn/1", "group": g, "source": URL.format(f=f), "built": dt.date.today().isoformat(),
               "basis": "Пояснения к ТН ВЭД ЕАЭС — Рекомендация Коллегии ЕЭК от 07.11.2017 № 21 с последующими изменениями (текст портала ЕЭК)",
               "general": general, "headings": heads}
        json.dump(obj, open(os.path.join(od, g + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        index[g] = {"headings": len(heads), "chars": len(general) + sum(map(len, heads.values()))}; total += len(heads)
    json.dump({"format": "tnved-psn-index/1", "built": dt.date.today().isoformat(), "groups": index}, open(os.path.join(od, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("групп", len(index), "позиций с пояснениями", total)
    if len(index) < 90: sys.exit("Разобрано меньше 90 групп")


if __name__ == "__main__":
    main()
