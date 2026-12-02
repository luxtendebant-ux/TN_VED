#!/usr/bin/env python3
"""
Восстановление полного текста ТН ВЭД ЕАЭС / ЕТТ ЕАЭС из официальных PDF портала ЕЭК
(https://eec.eaeunion.org/comission/department/catr/ett/) в формат tnved-base/1.

В отличие от файла ФНС сохраняются ВСЕ строки номенклатуры, включая строки-заголовки без кода
(«– – для коррекции зрения:»), коды 6/8/9 знаков, доп. единица измерения, ставка ввозной пошлины ЕТТ,
примечания к разделам и группам.

Запуск: python scripts/build_eec.py [--pdf-dir папка_с_pdf] [--out data]
Без --pdf-dir файлы скачиваются со страницы ЕЭК.
"""
import argparse, datetime as dt, html, json, os, re, subprocess, sys, urllib.parse, urllib.request

PAGE = "https://eec.eaeunion.org/comission/department/catr/ett/"
UA = {"User-Agent": "Mozilla/5.0 (tnved-tool data builder)"}
DASH = "–"
CODE_RE = re.compile(r"^\d{4}$|^\d{2}$|^\d{3}$|^\d$")


def fetch(url, timeout=400):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def download(pdf_dir):
    os.makedirs(pdf_dir, exist_ok=True)
    s = fetch(PAGE).decode("utf-8", "ignore")
    links = list(dict.fromkeys(html.unescape(m) for m in re.findall(r'href="([^"]+\.pdf)"', s)))
    for l in links:
        name = urllib.parse.unquote(l.split("/")[-1])
        if not (re.match(r"ru\.\d{2}_", name) or name.startswith("Примечания к")): continue
        p = os.path.join(pdf_dir, name)
        for old in os.listdir(pdf_dir):
            if old != name and ((name.startswith("ru.") and old[:6] == name[:6])):
                os.remove(os.path.join(pdf_dir, old))
        if os.path.exists(p) and os.path.getsize(p) > 5000: continue
        for attempt in range(4):
            try:
                data = fetch("https://eec.eaeunion.org" + urllib.parse.quote(urllib.parse.unquote(l)))
                open(p, "wb").write(data)
                break
            except Exception as e:
                print("  повтор", name, e, file=sys.stderr)


def clean(s):
    s = re.sub(r"\s+", " ", s or "").strip()
    s = re.sub(r"(?<=[A-Za-zА-Я]\d) (?=\))|(?<=[A-Za-z]\d) (?=[A-Z])", "", s)   # химические формулы: «P2 O5 )» → «P2O5)»
    return s


SUP = str.maketrans("0123456789-–", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁻")


def group_lines(words, tol=3.0):
    """Строки по вертикали. Мелкие (над-/подстрочные) фрагменты не образуют своих строк, а
    присоединяются к ближайшей строке и помечаются: sup=True (выше середины строки) или sub=True."""
    big = [w for w in words if not w.get("small")]
    small = [w for w in words if w.get("small")]
    lines, cur, top = [], [], None
    for w in sorted(big, key=lambda w: (round(w["top"], 1), w["x0"])):
        if top is None or abs(w["top"] - top) <= tol:
            cur.append(w); top = w["top"] if top is None else top
        else:
            lines.append(cur); cur, top = [w], w["top"]
    if cur: lines.append(cur)
    spans = [(min(w["top"] for w in l), max(w["bottom"] for w in l)) for l in lines]
    for w in small:
        c = (w["top"] + w["bottom"]) / 2
        best = min(range(len(lines)), key=lambda k: abs((spans[k][0] + spans[k][1]) / 2 - c), default=None)
        if best is None or abs((spans[best][0] + spans[best][1]) / 2 - c) > 9:
            lines.append([w]); spans.append((w["top"], w["bottom"])); continue
        mid = (spans[best][0] + spans[best][1]) / 2
        w["sup"] = c < mid - 0.5
        lines[best].append(w)
    return [sorted(l, key=lambda w: w["x0"]) for l in lines]


def merge_sup(ln):
    """Над-/подстрочные фрагменты: ссылки на примечания → «⁽63С)⁾», м2/см3 → м²/см³, степени → 10⁻⁶,
    химические индексы (H2S, P2O5, B12) → обычные цифры, приклеенные к предыдущему слову."""
    out = []
    for w in ln:
        if not w.get("small"):
            out.append(dict(w)); continue
        t = w["text"]
        glue = out and w["x0"] - out[-1]["x1"] < 3.0
        if t.endswith(")") or re.fullmatch(r"\d{1,3}[СC]", t):
            t = "⁽" + t + "⁾"
        elif w.get("sup") and re.fullmatch(r"[-–]?\d{1,2}", t):
            prev = out[-1]["text"] if out else ""
            t = t.translate(SUP) if (re.search(r"(м|см|дм|мм|км|10)$", prev) or t.startswith(("-", "–"))) else "⁽" + t + "⁾"
        elif not w.get("sup") and re.fullmatch(r"\d{1,2}", t):
            pass   # подстрочный индекс формулы
        else:
            t = "⁽" + t + "⁾"
        if glue: out[-1] = dict(out[-1], text=out[-1]["text"] + t, x1=w["x1"])
        else: out.append(dict(w, text=t))
    return out


def parse_pdf(path):
    import pdfplumber
    pdf = pdfplumber.open(path)
    rows, cols, started, pre_text = [], None, False, []
    for pg in pdf.pages:
        words = pg.extract_words(x_tolerance=1.5, y_tolerance=2, extra_attrs=["size"])
        if words:
            sizes = sorted(w["size"] for w in words); base = sizes[len(sizes) // 2]
            for w in words:   # мелкий шрифт: ссылки на примечания, индексы, степени
                w["small"] = w["size"] < base * 0.8 and not re.fullmatch(r"[–\-]", w["text"])
        hdr = {w["text"]: w for w in words if w["text"] in ("Наименование", "Доп.", "Ставка")}
        if "Наименование" in hdr and "Ставка" in hdr:
            hb = max(w["bottom"] for w in words if w["text"] in ("Наименование", "Доп.", "Ставка", "изм.", "ВЭД", "США)"))
            cols = {"name": hdr["Наименование"]["x0"] - 45, "unit": (hdr.get("Доп.") or hdr["Наименование"])["x0"] - 14,
                    "rate": hdr["Ставка"]["x0"] - 12, "top": hb + 1}
            if not started:
                pre_text.append(pg.crop((0, 0, pg.width, hdr["Наименование"]["top"] - 30)).extract_text() or "")
            started = True
        elif not started:
            pre_text.append(pg.extract_text() or ""); continue
        if not cols: continue
        body = [w for w in words if w["top"] > cols["top"]] if ("Наименование" in hdr) else words
        for ln in group_lines(body):
            code, name, unit, rate = [], [], [], []
            ln = merge_sup(ln)
            for w in ln:
                t, x = w["text"], w["x0"]
                if x < cols["name"]:
                    if re.fullmatch(r"\d{1,4}", t): code.append(t)
                elif x < cols["unit"]: name.append(t)
                elif x < cols["rate"]: unit.append(t)
                else: rate.append(t)
            name_s = " ".join(name)
            if not (code or name or unit or rate): continue
            if (re.fullmatch(r"\d+", " ".join(code + name)) and not rate and not unit and len(ln) == 1
                    and (ln[0]["top"] > pg.height * 0.94 or ln[0]["top"] < pg.height * 0.05)): continue   # номер страницы
            if not code and re.match(r"^[IVX]+\.\s+[А-ЯЁ]", name_s) and name_s.upper() == name_s:
                rows.append({"code": "", "name": name_s, "unit": "", "rate": "", "subchapter": True}); continue   # подгруппа («II. КИСЛОТЫ …»)
            if not code and rows and rows[-1].get("subchapter") and name_s.upper() == name_s and not name_s.startswith(DASH):
                rows[-1]["name"] += " " + name_s; continue
            if code and not name and not unit and not rate and rows and re.fullmatch(r"\d{4}", "".join(code)) and len(ln) == 1 \
                    and re.search(r"(позици[ия]|позиций|группы|подсубпозиции|субпозиции)\s*$", rows[-1]["name"]):
                rows[-1]["name"] += " " + "".join(code); continue   # перенос номера позиции на новую строку
            if code or re.match(r"^–\s", name_s) or name_s == DASH or not rows:
                rows.append({"code": "".join(code), "name": name_s, "unit": " ".join(unit), "rate": " ".join(rate)})
            else:
                r = rows[-1]
                if name_s: r["name"] += " " + name_s
                if unit: r["unit"] = (r["unit"] + " " + " ".join(unit)).strip()
                if rate: r["rate"] = (r["rate"] + " " + " ".join(rate)).strip()
    return rows, "\n".join(pre_text)


def dash_level(name):
    m = re.match(r"^((?:–\s*)+)", name)
    return m.group(1).count(DASH) if m else 0


def split_pre(text, grp):
    """Возвращает (раздел, название раздела, примечания к разделу, название группы, примечания к группе)."""
    sec = sec_name = sec_notes = ""
    t = text
    m = re.search(r"РАЗДЕЛ\s+([IVXL]+)", t)
    g = re.search(r"ГРУППА\s+0?%d\b" % int(grp), t)
    if m and g and m.start() < g.start():
        sec = m.group(1)
        block = t[m.end():g.start()]
        pm = re.search(r"Примечани[яе]", block)
        sec_name = clean(block[:pm.start()] if pm else block)
        sec_notes = block[pm.start():].strip() if pm else ""
    gblock = t[g.end():] if g else t
    pm = re.search(r"Примечани[яе]|Дополнительн", gblock)
    gname = clean(gblock[:pm.start()] if pm else gblock)
    gnotes = gblock[pm.start():].strip() if pm else ""
    return sec, sec_name, sec_notes, gname, gnotes


def parse_ett_notes(pdf_dir, prefix="Примечания к ЕТТ"):
    """Примечания к ЕТТ / к ТН ВЭД (последняя редакция): {"128С": "Ставка … применяется с … по …"}."""
    files = sorted((f for f in os.listdir(pdf_dir) if f.startswith(prefix) and f.endswith(".pdf")),
                   key=lambda f: (lambda d: d[6:] + d[3:5] + d[:2])(re.search(r"(\d{2}\.\d{2}\.\d{4})", f).group(1)))
    if not files: return {}, ""
    f = files[-1]
    txt = subprocess.run(["pdftotext", "-layout", os.path.join(pdf_dir, f), "-"], capture_output=True, text=True).stdout
    lines = txt.splitlines()
    # в PDF метка примечания («804С)») стоит рядом с первой строкой абзаца — сверху или снизу; абзац начинается с отступа
    labels = [(i, m.group(1).replace("C", "С")) for i, l in enumerate(lines) for m in [re.match(r"^\s*(\d{1,3}[СC]?)\)\s*$", l)] if m]
    lab_idx = {i for i, _ in labels}
    starts = [i for i, l in enumerate(lines) if i not in lab_idx and re.match(r"^\s{4,}\S", l) and not re.match(r"^\s*_+\s*$", l)]
    def para(st):
        out = [lines[st].strip()]
        for k in range(st + 1, len(lines)):
            if k in starts_set: break
            if k in lab_idx: continue
            if lines[k].strip() and not re.match(r"^\s*_+\s*$", lines[k]): out.append(lines[k].strip())
        return " ".join(out)
    starts_set = set(starts); used, notes = set(), {}
    for i, lab in labels:
        cand = sorted((abs(st - i) + (0.5 if st < i else 0), st) for st in starts if st not in used and abs(st - i) <= 4)
        if not cand: continue
        st = cand[0][1]; used.add(st); notes[lab] = para(st)
    notes = {k: clean(v) for k, v in notes.items()}
    d = re.search(r"(\d{2}\.\d{2}\.\d{4})", f).group(1)
    return notes, f"{d[6:]}-{d[3:5]}-{d[:2]}"


ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50}
def roman2int(r):
    n = 0
    for i, c in enumerate(r):
        v = ROMAN[c]; n += -v if i + 1 < len(r) and ROMAN[r[i + 1]] > v else v
    return n


def build(pdf_dir, out):
    files = sorted(f for f in os.listdir(pdf_dir) if re.match(r"ru\.\d{2}_.*\.pdf$", f) and os.path.getsize(os.path.join(pdf_dir, f)) > 5000)
    nodes, notes, groups_meta, problems, cur_sec = [], {}, {}, [], ""
    for f in files:
        grp = f[3:5]
        dm = re.search(r"(\d{2}\.\d{2}\.\d{4})\.pdf$", f)
        gdate = (lambda d: f"{d[6:]}-{d[3:5]}-{d[:2]}")(dm.group(1)) if dm else ""
        try:
            rows, pre = parse_pdf(os.path.join(pdf_dir, f))
        except Exception as e:
            problems.append(f"{f}: {e}"); continue
        sec, sec_name, sec_notes, gname, gnotes = split_pre(pre, grp)
        if sec:
            cur_sec = "S%02d" % roman2int(sec)
            nodes.append([cur_sec, sec_name, "", ""])
            if sec_notes: notes[cur_sec] = sec_notes
        nodes.append([grp, gname, "", "", cur_sec])
        if gnotes: notes[grp] = gnotes
        groups_meta[grp] = {"file": f, "date": gdate}
        stack, head, cnt = {}, None, 0
        for r in rows:
            sup = lambda x: re.sub(r"(м|см|дм|мм|км)⁽([23])⁾", lambda m: m.group(1) + "²³"[int(m.group(2)) - 2], x)
            if r.get("subchapter"):
                groups_meta.setdefault(grp, {}).setdefault("subchapters", []).append(clean(r["name"])); continue
            name = clean(r["name"]); code = r["code"]; r["unit"] = clean(r["unit"])
            if code and not code.startswith(grp):
                problems.append(f"{grp}: код {code} вне группы"); continue
            if code and len(code) == 4:
                head = code; stack = {}
                nodes.append([code, name.rstrip(":"), "", ""]); cnt += 1; continue
            lvl = dash_level(name)
            if code and lvl == 0 and code[:4] != head:   # позиция без деления: «0409 00 000 0 Мед натуральный», «8712 00 …»
                head = code[:4]; stack = {}
                nodes.append([head, name.rstrip(":"), "", ""]); cnt += 1
            plain = re.sub(r"^(?:–\s*)+", "", name).rstrip(":").strip()
            for k in [k for k in stack if k >= lvl]: del stack[k]
            path = " → ".join(stack[k] for k in sorted(stack) if k < lvl)
            stack[lvl] = plain
            if code:
                if len(code) not in (6, 8, 9, 10): problems.append(f"{grp}: необычная длина кода {code}")
                nodes.append([code, name, "", "", "", path, clean(r["rate"]), clean(r["unit"])]); cnt += 1
        groups_meta[grp]["rows"] = cnt
    if len(groups_meta) < 90:
        sys.exit(f"Разобрано только {len(groups_meta)} групп из 96 — данные не перезаписаны")
    ver = max((g["date"] for g in groups_meta.values() if g["date"]), default="")
    ett_notes, ett_ver = parse_ett_notes(pdf_dir)
    tn_notes, tn_ver = parse_ett_notes(pdf_dir, "Примечания к ТН ВЭД")
    obj = {"format": "tnved-base/1", "id": "eec_tnved", "title": "ТН ВЭД ЕАЭС и ЕТТ ЕАЭС — полный текст (PDF ЕЭК, восстановлен)",
           "country": "EAEU", "lang": "ru", "digits": 10, "kind": "tnved", "official": True,
           "source_page": PAGE, "version": ver, "built": dt.date.today().isoformat(),
           "warning": "Текст восстановлен автоматически из PDF ЕЭК по группам (даты редакций групп различаются, последняя — " + ver +
                      "). Возможны ошибки распознавания; юридически значим текст решений Совета ЕЭК.",
           "fields": ["code", "name", "from", "to", "parent", "path", "rate", "unit"], "groups": groups_meta,
           "problems": problems[:200], "notes": notes, "ett_notes": ett_notes, "ett_notes_version": ett_ver, "tnved_notes": tn_notes, "tnved_notes_version": tn_ver, "nodes": nodes}
    os.makedirs(out, exist_ok=True)
    p = os.path.join(out, "tnved_eec.json")
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    leaves = sum(1 for n in nodes if len(n[0]) == 10)
    print(f"  -> {p}: {os.path.getsize(p)/1e6:.2f} MB; групп {len(groups_meta)}, записей {len(nodes)}, 10-значных {leaves}, проблем {len(problems)}")
    import hashlib
    return {"file": "tnved_eec.json", "id": "eec_tnved", "title": obj["title"], "version": ver, "count": len(nodes),
            "sha": hashlib.sha1(open(p, "rb").read()).hexdigest()[:12]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--pdf-dir", default="eec_pdf"); ap.add_argument("--out", default="data")
    ap.add_argument("--no-download", action="store_true")
    a = ap.parse_args()
    if not a.no_download: download(a.pdf_dir)
    info = build(a.pdf_dir, a.out)
    mp = os.path.join(a.out, "manifest.json")
    man = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else {"format": "tnved-manifest/1", "bases": []}
    man["bases"] = [b for b in man.get("bases", []) if b["file"] != info["file"]] + [info]
    man["bases"].sort(key=lambda b: b["file"]); man["updated"] = dt.date.today().isoformat()
    json.dump(man, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
