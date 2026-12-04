#!/usr/bin/env python3
"""
Зеркальная статистика торговли России по субпозициям ГС (6 знаков) — UN Comtrade (публичный API, без ключа).
Импорт России = экспорт стран-партнёров в Россию (flow X, partner 643);
экспорт России = импорт стран-партнёров из России (flow M, partner 643).
Официальная детальная статистика ФТС России по кодам ТН ВЭД не публикуется (с 2022 г.), поэтому используется
зеркальная статистика — оценка, а не данные российской таможни.

Запуск: python scripts/build_stats.py [--year 2024] [--out data]
"""
import argparse, datetime as dt, json, os, sys, time, urllib.request, urllib.error

API = "https://comtradeapi.un.org/public/v1/preview/C/A/HS?period={y}&partnerCode=643&cmdCode={c}&flowCode={f}"


def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "tnved-tool stats"}), timeout=90) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            wait = 3 + 2 * i if e.code in (429, 500, 502, 503, 504) else None
            if wait is None: raise
            time.sleep(wait)
        except Exception:
            time.sleep(3 + 2 * i)
    raise RuntimeError("Comtrade не отвечает: " + url)


def fetch(codes, flow, year, acc, rep):
    d = get(API.format(y=year, c=",".join(codes), f=flow))
    rows = d.get("data") or []
    if (d.get("count") or 0) >= 500 and len(codes) > 1:   # лимит предпросмотра — делим пакет
        h = len(codes) // 2
        fetch(codes[:h], flow, year, acc, rep); fetch(codes[h:], flow, year, acc, rep); return
    for r in rows:
        if r.get("partner2Code") not in (0, None) or r.get("customsCode") not in ("C00", None) or r.get("motCode") not in (0, None) or str(r.get("mosCode")) not in ("0", "None"):
            continue
        c = r["cmdCode"]; v = r.get("primaryValue") or 0
        acc[c] = acc.get(c, 0) + v; rep.setdefault(c, set()).add(r["reporterCode"])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--year", type=int, default=dt.date.today().year - 2); ap.add_argument("--out", default="data")
    ap.add_argument("--batch", type=int, default=20)
    a = ap.parse_args()
    hs = json.load(open(os.path.join(a.out, "hs_wco.json"), encoding="utf-8"))
    codes = sorted({n[0] for n in hs["nodes"] if len(n[0]) == 6})
    res = {"format": "tnved-stats/1", "source": "UN Comtrade (зеркальная статистика: данные стран — партнёров России)", "year": a.year,
           "built": dt.date.today().isoformat(), "unit": "USD",
           "note": "Импорт России — экспорт стран-партнёров в Россию; экспорт России — импорт стран-партнёров из России. Уровень — 6 знаков ГС. Оценка, не данные ФТС России.",
           "imp": {}, "exp": {}, "imp_reporters": {}, "exp_reporters": {}}
    for flow, key in (("X", "imp"), ("M", "exp")):
        acc, rep = {}, {}
        for i in range(0, len(codes), a.batch):
            fetch(codes[i:i + a.batch], flow, a.year, acc, rep)
            if i % 400 < a.batch: print(key, i, "/", len(codes), flush=True)
            time.sleep(2.0)   # публичный API ограничивает частоту запросов
        res[key] = {c: round(v) for c, v in acc.items() if v}
        res[key + "_reporters"] = {c: len(s) for c, s in rep.items()}
    p = os.path.join(a.out, "stats_ru_mirror.json")
    json.dump(res, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("->", p, len(res["imp"]), len(res["exp"]))


if __name__ == "__main__":
    main()
