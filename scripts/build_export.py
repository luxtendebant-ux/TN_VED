#!/usr/bin/env python3
"""
Ставки вывозных таможенных пошлин РФ: постановление Правительства РФ от 27.11.2021 № 2068
(ставки за пределы таможенной территории ЕАЭС; отдельно — лесоматериалы) в действующей редакции.
Текст берётся из СПС «КонсультантПлюс» (некоммерческая интернет-версия) — консолидированная редакция официального акта.
Результат: data/export_duties_ru.json (формат tnved-exportduty/1).
"""
import argparse, datetime as dt, json, os, re, sys, urllib.request
from bs4 import BeautifulSoup

BASE = "https://www.consultant.ru/document/cons_doc_LAW_401724/"
PARTS = {"main": "540db87e71ba8e36a3a3b6c46d496f05d1902c0a", "timber": "43d7f30b15b48c2c5f8625f5c0b321e4128c9a49"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r:
        return r.read().decode("utf-8", "ignore")


def clean(s): return re.sub(r"\s+", " ", s or "").strip()


def ref(s): return re.sub(r"\s*<(\d+)[СC]>", lambda m: "⁽" + m.group(1) + "С)⁾", s).replace("м 3", "м³")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="data"); ap.add_argument("--html-dir")
    a = ap.parse_args()
    rows, notes, edition = [], {}, ""
    for part, pid in PARTS.items():
        html = open(os.path.join(a.html_dir, pid + ".html"), encoding="utf-8", errors="ignore").read() if a.html_dir else get(BASE + pid + "/")
        soup = BeautifulSoup(html, "html.parser")
        txt = clean(soup.get_text(" "))
        m = re.search(r"\(ред\. от (\d{2}\.\d{2}\.\d{4})\)", txt); edition = edition or (m.group(1) if m else "")
        for tr in soup.find_all("tr"):
            tds = [clean(td.get_text(" ")) for td in tr.find_all(["td", "th"])]
            if len(tds) < 3 or not re.match(r"^(из )?\d{4}", tds[0]): continue
            part_of = tds[0].startswith("из ")
            code = re.sub(r"\D", "", tds[0])
            rows.append({"c": code, "part": part_of, "n": ref(tds[1]), "r": ref(re.sub(r"\(введено.*|\(в ред\..*", "", tds[2]).strip()), "t": part})
        for p in soup.find_all(["p", "div"]):
            t = clean(p.get_text(" "))
            mm = re.match(r"^<(\d+)[СC]>\s*(.+)$", t)
            if mm and len(t) < 3000: notes.setdefault(mm.group(1) + "С", mm.group(2))
    if len(rows) < 200: sys.exit(f"Разобрано только {len(rows)} строк — данные не перезаписаны")
    ed_iso = "-".join(reversed(edition.split("."))) if edition else ""
    obj = {"format": "tnved-exportduty/1", "act": "Постановление Правительства РФ от 27.11.2021 № 2068 «О ставках вывозных таможенных пошлин на товары, вывозимые из Российской Федерации за пределы таможенной территории Евразийского экономического союза»",
           "edition": ed_iso, "source": BASE, "built": dt.date.today().isoformat(),
           "default": "Код в перечне не указан — вывозная таможенная пошлина постановлением № 2068 не установлена (0).",
           "caveat": "По отдельным товарам ставки вывозных пошлин рассчитываются по формулам, установленным иными актами (в т. ч. нефть и нефтепродукты, зерновые), а также действуют временные меры; проверьте по действующим актам на дату вывоза.",
           "notes": notes, "rows": rows}
    p = os.path.join(a.out, "export_duties_ru.json")
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("->", p, len(rows), "строк,", len(notes), "сносок, ред.", edition)


if __name__ == "__main__":
    main()
