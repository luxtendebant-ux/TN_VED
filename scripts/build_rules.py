#!/usr/bin/env python3
"""
Обязательные правила классификации → data/rules.json (формат tnved-rules/1).

Источники (тексты в rules_src/, извлечены из файлов, предоставленных пользователем 07.12.2026):
  * Разъяснения о классификации отдельных видов товаров, утв. приказом ФТС России от 17.11.2021 № 995
    (сводная редакция с изменениями по приказ ФТС России от 17.07.2026 № 641, вступ. в силу 25.09.2026) — по пунктам;
  * приказ ФТС России от 17.07.2026 № 641 (пункты 338–352);
  * примечания и общие положения Пояснений к группам 73, 84, 85, 90 и разделам XV, XVI ТН ВЭД ЕАЭС;
  * таблица классификации INN (ВТО / решения Комитета по ГС ВТамО, обновлено 07.2025) — справочная,
    по собственному указанию документа не имеет юридического или официального статуса.
ОПИ и Пояснения к ОПИ — отдельно, data/docs_official.json (scripts/build_docs.py).

Запуск: python scripts/build_rules.py [--src rules_src] [--out data]
"""
import argparse, datetime as dt, json, os, re

HDR = re.compile(r"^\s*(Стр № \d+ \(CTM|ПРИКАЗ ФТС России № 995 от 17\.11\.2021\. Об утверждении|Евразийского экономического союза отдельных видов товаров\s*$)")
CODE = re.compile(r"(?<![\d.,])(\d{4})((?: \d{2})(?: \d{3})?(?: \d)?)?(?!\d|,\d)")


def codes_in(text):
    out = []
    for m in CODE.finditer(text):
        head, rest = m.group(1), (m.group(2) or "")
        c = head + rest.replace(" ", "")
        pre = text[max(0, m.start() - 40):m.start()].lower()
        if not rest:   # 4 знака — только как «товарная позиция NNNN»
            if not re.search(r"позици[ияйях]+\s*$|позиций\s+$|позициях\s+$|группы\s+$", pre): continue
            if re.match(r"(19|20)\d\d$", head) and "позиц" not in pre: continue
        if head[:2] > "97" or head[:2] == "00": continue
        out.append(c)
    seen, res = set(), []
    for c in out:
        if c not in seen: seen.add(c); res.append(c)
    return res


def parse_995(path):
    lines = open(path, encoding="utf-8").read().split("\n")
    clean, skip = [], 0
    start = next(i for i, ln in enumerate(lines) if "к приказу ФТС России от 17 ноября 2021 г. № 995" in ln)   # текст Разъяснений (приложение)
    for ln in lines[start + 1:]:
        if HDR.match(ln): continue
        if re.match(r"^\s*\+ Дополнительная информация", ln): continue
        clean.append(ln.rstrip())
    points, cur, expect = [], None, 1
    head_re = re.compile(r"^(\s*)(\d{1,3})\.\s+(\S.*)$")
    for ln in clean:
        m = head_re.match(ln)
        if m and int(m.group(2)) == expect and not re.match(r"^\d+\.", m.group(3)) and (len(m.group(1)) >= 6 or len(m.group(3)) < 110):
            if cur: points.append(cur)
            cur = {"n": expect, "title": m.group(3).strip(), "lines": [], "open": True}; expect += 1; continue
        if cur is not None:
            if cur["open"] and ln.strip() and len(ln) - len(ln.lstrip()) >= 10 and not re.match(r"^\s*\d+\.\d+\.", ln): cur["title"] += " " + ln.strip(); continue
            if ln.strip(): cur["open"] = False
            cur["lines"].append(ln.strip())
    if cur: points.append(cur)
    out = []
    for p in points:
        t = re.sub(r"\n{2,}", "\n", "\n".join(x for x in p["lines"])).strip()
        # продолжение многострочного заголовка (центрированные строки до первого подпункта N.M.)
        out.append({"n": p["n"], "title": p["title"], "text": t, "codes": codes_in(p["title"] + "\n" + t),
                    "lost": bool(re.match(r"^(Утратил|Исключ)", t) or re.search(r"утратил силу", p["title"], re.I))})
    # хвост последнего пункта: приложения и таблицы размеров — отдельно не выделяются
    return out


def parse_inn(path):
    rows = []
    rx = re.compile(r"^(.+?)\s+(\d{4}\.\d{2})\s+(.*)$")
    for ln in open(path, encoding="utf-8"):
        ln = ln.strip()
        m = rx.match(ln)
        if not m or len(m.group(1)) > 90: continue
        name, hs, rest = m.group(1).strip(), m.group(2), m.group(3)
        if name.lower().startswith(("product", "таблица")): continue
        cas = re.findall(r"\b\d{2,7}-\d{2}-\d\b", rest)
        prev = re.findall(r"HSC/\d+ \((\d{4}\.\d{2})\)", rest)
        sess = re.search(r"HSC/(\d+)\s+(\d{4})", rest)
        rows.append({"n": name, "hs": hs.replace(".", ""), "cas": cas[:2], "prev": prev[:1], "hsc": ("HSC/" + sess.group(1) + " (" + sess.group(2) + ")") if sess else ""})
    return rows


def split_notes(path):
    t = open(path, encoding="utf-8").read().strip()
    first = t.split("\n", 2)
    return {"title": " ".join(first[:2]).strip(), "text": t}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--src", default="rules_src"); ap.add_argument("--out", default="data")
    a = ap.parse_args(); S = lambda f: os.path.join(a.src, f)
    p995 = parse_995(S("fts995_consolidated.txt"))
    nums = [p["n"] for p in p995]
    assert nums == list(range(1, len(nums) + 1)) and len(nums) >= 352, ("995: пункты не по порядку", nums[-5:], len(nums))
    inn = parse_inn(S("inn_table_2025-07.txt"))
    assert len(inn) > 5000, ("INN: мало строк", len(inn))
    res = {
        "format": "tnved-rules/1", "built": dt.date.today().isoformat(),
        "docs": [
            {"id": "fts995", "title": "Разъяснения о классификации отдельных видов товаров (приказ ФТС России № 995)", "type": "fts_class", "official": True, "mandatory": True, "rank": 3,
             "requisites": "Приказ ФТС России от 17.11.2021 № 995 (зарег. Минюстом России 10.01.2022 № 66793), сводная редакция с изм. по приказ ФТС России от 17.07.2026 № 641 (вступ. в силу 25.09.2026)",
             "note": "Пункты 1–%d. Обязательны для таможенных органов РФ (ч. 1 ст. 19 Федерального закона от 03.08.2018 № 289-ФЗ). Текст сводной редакции — из справочной системы «ВЭД-Инфо» 17.91 от 20.11.2026; юридически значим текст на портале pravo.gov.ru." % len(p995)},
            {"id": "fts641", "title": "Приказ ФТС России от 17.07.2026 № 641 (дополнение Разъяснений пунктами 338–352)", "type": "fts_class", "official": True, "mandatory": True, "rank": 3,
             "requisites": "Приказ ФТС России от 17.07.2026 № 641 (зарег. Минюстом России 24.08.2026 № 87958, опубл. 25.08.2026, вступ. в силу 25.09.2026)", "note": "Включён в сводную редакцию приказа № 995."},
            {"id": "notes", "title": "Примечания и общие положения Пояснений: разделы XV, XVI; группы 73, 84, 85, 90", "type": "eec_explan", "official": True, "mandatory": True, "rank": 1,
             "requisites": "ТН ВЭД ЕАЭС (Решение Совета ЕЭК от 14.09.2021 № 80 с изм.); Пояснения — Рекомендация Коллегии ЕЭК от 07.11.2017 № 21 с изм.", "note": "Применяются для товаров этих разделов и групп."},
            {"id": "inn", "title": "Таблица классификации INN (ВТО, решения Комитета по ГС ВТамО), обновлено 07.2025", "type": "intl_ref", "official": False, "mandatory": True, "rank": 2,
             "requisites": "Таблица INN, обновление 07.2025 (%d наименований)" % len(inn), "note": "Документ сам указывает, что не имеет юридического или официального статуса; отражает решения Комитета по ГС ВТамО на уровне 6 знаков ГС. Используется как ориентир с проверкой по ТН ВЭД ЕАЭС."},
        ],
        "fts995": p995,
        "inn": inn,
        "groups": {g: split_notes(S("group%s.txt" % g)) for g in ("73", "84", "85", "90")},
        "sections": {s: split_notes(S("section%s.txt" % s)) for s in ("XV", "XVI")},
        "sectionGroups": {"XV": [str(g) for g in range(72, 84)], "XVI": ["84", "85"]},
    }
    p = os.path.join(a.out, "rules.json")
    json.dump(res, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("->", p, "995:", len(p995), "INN:", len(inn), "bytes:", os.path.getsize(p))


if __name__ == "__main__":
    main()
