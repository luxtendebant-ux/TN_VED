#!/usr/bin/env python3
"""
Сборка справочников ТН ВЭД / HS в единый формат tnved-base/1 (папка data/).

Источники (проверены 02.12.2026):
  fns  — ФНС России, классификатор ТН ВЭД (TNVED.ZIP, cp866, разделитель «|»)
  tws  — TWS.BY, ежедневная выгрузка действующих кодов ТН ВЭД ЕАЭС (xlsx; «как есть»)
  wco  — Гармонизированная система (HS 2022, 6 знаков, EN) — datasets/harmonized-system (UN Comtrade)
  us   — USITC, Harmonized Tariff Schedule of the United States (JSON export)

Запуск:  python scripts/build_data.py [--only fns,wco,us,tws] [--out data] [--fns-zip путь]
Переменная окружения INCLUDE_TWS=true включает TWS (по умолчанию — выключено).
"""
import argparse, csv, datetime as dt, io, json, os, re, sys, urllib.request, zipfile

FNS_URL = os.environ.get("FNS_URL") or "https://data.nalog.ru/html/sites/www.new.nalog.ru/2023/program/TNVED.ZIP"
TWS_URL = "https://www.tws.by/tws/tnved/download/excel"
WCO_URL = "https://raw.githubusercontent.com/datasets/harmonized-system/main/data/harmonized-system.csv"
US_URL = "https://hts.usitc.gov/reststop/exportList?from=0100&to=9999&format=JSON&styles=false"
UA = {"User-Agent": "Mozilla/5.0 (tnved-tool data builder)"}
TODAY = dt.date.today().isoformat()


def get(url, timeout=300):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def save(out, name, obj):
    p = os.path.join(out, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    print(f"  -> {p}: {os.path.getsize(p)/1e6:.2f} MB, {len(obj['nodes'])} записей")
    import hashlib
    return {"file": name, "id": obj["id"], "title": obj["title"], "version": obj.get("version"), "count": len(obj["nodes"]),
            "sha": hashlib.sha1(open(p, "rb").read()).hexdigest()[:12]}


def dmy2iso(s):
    s = (s or "").strip()
    m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})$", s)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def clean(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


def dash_level(name):
    m = re.match(r"^((?:-\s*)+)", name)
    return m.group(1).count("-") if m else 0


# ---------------------------------------------------------------- ФНС
def build_fns(out, zip_path=None):
    print("ФНС: загрузка", zip_path or FNS_URL)
    raw = open(zip_path, "rb").read() if zip_path else get(FNS_URL)
    z = zipfile.ZipFile(io.BytesIO(raw))
    files = {n.upper(): n for n in z.namelist()}

    def rows(fname):
        txt = z.read(files[fname]).decode("cp866", errors="replace")
        lines = [l for l in txt.splitlines() if l.strip()]
        header = lines[0].split("|")
        return header, [l.split("|") for l in lines[1:]]

    MIN_TO = "2022-01-01"   # действующая редакция ТН ВЭД ЕАЭС (ГС 2022) + всё, что действовало после этой даты
    nodes, notes, versions = [], {}, []

    h, r1 = rows("TNVED1.TXT"); versions.append(h[1])
    for f in r1:
        sec, name, note, d1, d2 = f[0], clean(f[1]), clean(f[2]), dmy2iso(f[3]), dmy2iso(f[4])
        if d2 and d2 < MIN_TO: continue
        nodes.append(["S" + sec, name, d1, d2]);
        if note: notes["S" + sec] = note
    h, r2 = rows("TNVED2.TXT"); versions.append(h[1])
    for f in r2:
        sec, grp, name, note, d1, d2 = f[0], f[1], clean(f[2]), clean(f[3]), dmy2iso(f[4]), dmy2iso(f[5])
        if d2 and d2 < MIN_TO: continue
        nodes.append([grp, name, d1, d2, "S" + sec])
        if note: notes[grp] = note
    h, r3 = rows("TNVED3.TXT"); versions.append(h[1])
    head_name = {}
    for f in r3:
        code, name, d1, d2 = f[0] + f[1], clean(f[2]).rstrip(":"), dmy2iso(f[3]), dmy2iso(f[4])
        if d2 and d2 < MIN_TO: continue
        nodes.append([code, name, d1, d2]);
        if not d2: head_name[code] = name
    h, r4 = rows("TNVED4.TXT"); versions.append(h[1])
    by_head = {}
    for f in r4:
        code, name, d1, d2 = f[0] + f[1] + f[2], clean(f[3]), dmy2iso(f[4]), dmy2iso(f[5])
        if d2 and d2 < MIN_TO: continue
        by_head.setdefault(code[:4], []).append([code, name, d1, d2])
    # путь (контекст) по уровням дефисов — только для действующих строк
    for head, lst in by_head.items():
        lst.sort(key=lambda x: (x[0], x[2]))
        stack = {}
        for code, name, d1, d2 in lst:
            lvl = dash_level(name)
            path = ""
            if not d2 and lvl:
                for k in [k for k in stack if k >= lvl]: del stack[k]
                # в файле ФНС нет строк-заголовков без кода, поэтому «родителем» считаем только
                # строку, значащая часть кода которой является префиксом текущего кода
                chain = [stack[k][1] for k in sorted(stack)
                         if k < lvl and code.startswith(stack[k][0].rstrip("0") or stack[k][0])]
                path = " → ".join(chain)
                stack[lvl] = (code, re.sub(r"^(?:-\s*)+", "", name).rstrip(":"))
            node = [code, name, d1, d2]
            if path: node += ["", path]
            nodes.append(node)
    ver = max(v for v in versions if re.match(r"\d{8}$", v))
    ver = f"{ver[:4]}-{ver[4:6]}-{ver[6:]}"
    obj = {"format": "tnved-base/1", "id": "fns_tnved", "title": "ТН ВЭД ЕАЭС — классификатор ФНС России (TNVED.ZIP)",
           "country": "EAEU", "lang": "ru", "digits": 10, "kind": "tnved", "official": True,
           "source_url": FNS_URL, "source_page": "https://www.nalog.gov.ru/rn77/program/5961290/",
           "version": ver, "built": TODAY,
           "warning": "Версия файла ФНС: " + ver + ". Изменения ТН ВЭД ЕАЭС, принятые после этой даты, в файле отсутствуют — сверяйте с ЕТТ ЕАЭС / актуальным справочником.",
           "fields": ["code", "name", "from", "to", "parent", "path"], "notes": notes, "nodes": nodes}
    return save(out, "tnved_fns.json", obj)


# ---------------------------------------------------------------- TWS
def build_tws(out, xlsx_path=None):
    import openpyxl
    print("TWS: загрузка", xlsx_path or TWS_URL)
    raw = open(xlsx_path, "rb").read() if xlsx_path else get(TWS_URL)
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True)
    info = {r[0]: r[1] for r in wb.worksheets[0].iter_rows(values_only=True) if r and r[0]}
    ver = dmy2iso(str(info.get("Актуальность данных", ""))) or TODAY
    nodes = []
    for i, r in enumerate(wb.worksheets[1].iter_rows(values_only=True)):
        if i == 0 or not r or not r[0]: continue
        code = re.sub(r"\D", "", str(r[0]))
        if len(code) != 10: continue
        name = clean(str(r[1] or "").replace("🠺", "→"))
        since = re.search(r"\(с (\d{2}\.\d{2}\.\d{4})\)", name)
        nodes.append([code, name, dmy2iso(since.group(1)) if since else "", "", "", "", clean(str(r[2] or ""))])
    obj = {"format": "tnved-base/1", "id": "tws_tnved", "title": "ТН ВЭД ЕАЭС — действующие коды и ставки (TWS.BY, ежедневная выгрузка)",
           "country": "EAEU", "lang": "ru", "digits": 10, "kind": "tnved", "official": False,
           "source_url": TWS_URL, "source_page": "https://www.tws.by/tws/tnved/download", "version": ver, "built": TODAY,
           "warning": "Неофициальный источник: файл предоставляется TWS «как есть, без гарантий». Ставки — справочно, сверяйте с ЕТТ ЕАЭС.",
           "fields": ["code", "name", "from", "to", "parent", "path", "rate"], "nodes": nodes}
    return save(out, "tnved_tws.json", obj)


# ---------------------------------------------------------------- WCO HS
def build_wco(out):
    print("WCO HS: загрузка", WCO_URL)
    txt = get(WCO_URL).decode("utf-8")
    nodes, secs = [], set()
    for r in csv.DictReader(io.StringIO(txt)):
        if r["section"] not in secs:
            secs.add(r["section"])
        nodes.append([r["hscode"], clean(r["description"]), "", "", "" if r["parent"] == "TOTAL" else r["parent"]])
    obj = {"format": "tnved-base/1", "id": "wco_hs2022", "title": "Гармонизированная система (HS 2022), 6 знаков, англ.",
           "country": "WCO", "lang": "en", "digits": 6, "kind": "hs", "official": False,
           "source_url": WCO_URL, "source_page": "https://github.com/datasets/harmonized-system", "version": "HS 2022", "built": TODAY,
           "warning": "Данные UN Comtrade (лицензия PDDL). Официальный текст ГС — публикации ВТамО.",
           "fields": ["code", "name", "from", "to", "parent"], "nodes": nodes}
    return save(out, "hs_wco.json", obj)


# ---------------------------------------------------------------- US HTS
def build_us(out):
    print("US HTS: загрузка", US_URL)
    data = json.loads(get(US_URL))
    nodes, stack = [], {}
    for x in data:
        code = re.sub(r"\D", "", x.get("htsno") or "")
        desc = clean(x.get("description") or "")
        try: ind = int(x.get("indent") or 0)
        except ValueError: ind = 0
        for k in [k for k in stack if k >= ind]: del stack[k]
        path = " → ".join(stack[k] for k in sorted(stack))
        stack[ind] = desc.rstrip(":")
        if not code: continue   # строки-заголовки без кода участвуют только в пути
        nodes.append([code, desc, "", "", "", path, clean(x.get("general") or "")])
    obj = {"format": "tnved-base/1", "id": "us_hts", "title": "США — Harmonized Tariff Schedule (USITC)",
           "country": "US", "lang": "en", "digits": 10, "kind": "hs", "official": True,
           "source_url": US_URL, "source_page": "https://hts.usitc.gov/", "version": TODAY, "built": TODAY,
           "fields": ["code", "name", "from", "to", "parent", "path", "rate"], "nodes": nodes}
    return save(out, "hts_us.json", obj)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    ap.add_argument("--only", default="")
    ap.add_argument("--fns-zip"); ap.add_argument("--tws-xlsx")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    want = set(filter(None, a.only.split(","))) or {"fns", "wco", "us"} | ({"tws"} if os.environ.get("INCLUDE_TWS", "").lower() == "true" else set())
    man_path = os.path.join(a.out, "manifest.json")
    manifest = json.load(open(man_path, encoding="utf-8")) if os.path.exists(man_path) else {"bases": []}
    done, errors = [], []
    for key, fn in [("fns", lambda: build_fns(a.out, a.fns_zip)), ("tws", lambda: build_tws(a.out, a.tws_xlsx)),
                    ("wco", lambda: build_wco(a.out)), ("us", lambda: build_us(a.out))]:
        if key not in want: continue
        try: done.append(fn())
        except Exception as e:
            errors.append(f"{key}: {e}"); print("ОШИБКА", key, e, file=sys.stderr)
    bases = {b["file"]: b for b in manifest.get("bases", [])}
    for d in done: bases[d["file"]] = d
    bases = {k: v for k, v in bases.items() if os.path.exists(os.path.join(a.out, k))}
    manifest = {"format": "tnved-manifest/1", "updated": TODAY, "bases": sorted(bases.values(), key=lambda b: b["file"]), "errors": errors}
    json.dump(manifest, open(man_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("manifest:", man_path)
    if errors and not done: sys.exit(1)


if __name__ == "__main__":
    main()
