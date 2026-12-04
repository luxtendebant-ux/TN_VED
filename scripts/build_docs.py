#!/usr/bin/env python3
"""
База официальных документов для анализа (формат tnved-docs/1): ОПИ ТН ВЭД с Пояснениями,
письма и разъяснения ФТС, решения ЕЭК, законодательство. Источник — файлы в docs_src/ и описание docs_src/index.json.
Каждый документ делится на фрагменты (по заголовкам правил / пунктов, не длиннее ~1800 символов).
"""
import json, os, re, sys, datetime as dt


def rtf_text(path):
    from striprtf.striprtf import rtf_to_text
    raw = open(path, "rb").read().decode("cp1251", errors="replace")
    return rtf_to_text(raw, errors="ignore")


def chunks(text, maxlen=1800):
    lines = [l.strip() for l in text.splitlines()]
    out, title, buf = [], "", []
    def flush():
        t = " ".join(buf).strip()
        while t:
            part = t[:maxlen]
            if len(t) > maxlen:
                cut = part.rfind(". ");  part = part[:cut + 1] if cut > maxlen * 0.5 else part
            out.append({"title": title, "text": part.strip()}); t = t[len(part):].strip()
        buf.clear()
    for l in lines:
        if not l: continue
        if re.match(r"^(ПРАВИЛО\s+\d|ОСНОВНЫЕ ПРАВИЛА|Пояснения$|Статья\s+\d|Пункт\s+\d|\d+\.\s+[А-Я][^.]{0,80}$)", l):
            flush(); title = l if not l.startswith("Пояснения") else (title.split(" · ")[0] + " · Пояснения")
            continue
        buf.append(l)
    flush()
    return out


def main(src="docs_src", out="data"):
    idx = json.load(open(os.path.join(src, "index.json"), encoding="utf-8"))
    docs = []
    for d in idx:
        p = os.path.join(src, d["file"])
        text = rtf_text(p) if p.lower().endswith(".rtf") else open(p, encoding="utf-8").read()
        d = dict(d); d["chunks"] = chunks(text); d.pop("file", None)
        docs.append(d)
        print(d["id"], len(d["chunks"]), "фрагментов")
    json.dump({"format": "tnved-docs/1", "built": dt.date.today().isoformat(), "docs": docs},
              open(os.path.join(out, "docs_official.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:])
