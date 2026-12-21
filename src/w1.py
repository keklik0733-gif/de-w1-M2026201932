"""Həftə 1 — Mühit, formatlar və böyük fayllar.  Tələbə ID: M2026201932 (generator üçün 2026201932)

İstifadə:
  python src/w1.py stream    <csv>              # 3-cü addım: generator, pandas-sız
  python src/w1.py formats   <csv> <out_dir>    # 4-cü addım: JSONL / Parquet snappy / zstd
  python src/w1.py pandas    <csv>              # 5-ci addım: pandas chunksize
  python src/w1.py duckdb    <csv>              # 5-ci addım: DuckDB
  python src/w1.py compare   <csv> <out_json>   # 5-ci addım: üç üsul ayrı proseslərdə, müddət + yaddaş
Hər alt əmr nəticəni JSON kimi stdout-a çap edir.
"""
import csv, json, os, resource, subprocess, sys, time, tracemalloc
from collections import defaultdict


# ───────────── 3. Generatorla emal (pandas-sız) ─────────────
def read_rows(path):
    """CSV-ni sətir-sətir oxuyan generator. csv modulu dırnaq içindəki vergülü ('Bakı, Nərimanov') düzgün oxuyur."""
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        next(reader)                          # başlıq
        for row in reader:
            yield row


def parse_amount(raw):
    """'12.5' -> (12.5, False);  '12,5' (vergüllü onluq) -> (12.5, True);  başqa -> (None, True)."""
    try:
        return float(raw), False
    except ValueError:
        try:
            return float(raw.replace(",", ".")), True
        except ValueError:
            return None, True


def stream(path):
    tracemalloc.start()
    t = time.perf_counter()
    totals = defaultdict(float)
    rows = fixed = dropped = 0
    examples = []
    for _id, category, store, amount, _sold_at in read_rows(path):
        rows += 1
        value, was_bad = parse_amount(amount)
        if was_bad:
            if value is None:
                dropped += 1
                continue
            fixed += 1
            if len(examples) < 3:
                examples.append(amount)
        totals[(category, store)] += value
    elapsed = time.perf_counter() - t
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"method": "generator", "rows": rows, "comma_decimal_fixed": fixed, "dropped": dropped,
            "bad_examples": examples, "seconds": round(elapsed, 3), "tracemalloc_peak_mb": round(peak / 2**20, 2),
            "totals": {f"{c}|{s}": round(v, 2) for (c, s), v in sorted(totals.items())}}


# ───────────── 5. pandas chunksize ─────────────
def pandas_way(path):
    import pandas as pd
    t = time.perf_counter()
    parts = []
    for chunk in pd.read_csv(path, chunksize=200_000, dtype={"amount": "string"}):
        amt = chunk["amount"].str.replace(",", ".", regex=False).astype("float64")
        parts.append(chunk.assign(amount=amt).groupby(["category", "store"])["amount"].sum())
    res = pd.concat(parts).groupby(level=[0, 1]).sum()
    return {"method": "pandas_chunksize", "seconds": round(time.perf_counter() - t, 3),
            "totals": {f"{c}|{s}": round(v, 2) for (c, s), v in sorted(res.items())}}


# ───────────── 5. DuckDB ─────────────
def duckdb_way(path):
    import duckdb
    t = time.perf_counter()
    rows = duckdb.sql(f"""
        SELECT category, store, SUM(CAST(REPLACE(amount, ',', '.') AS DOUBLE)) AS total
        FROM read_csv('{path}', header=true, all_varchar=true)
        GROUP BY ALL ORDER BY ALL""").fetchall()
    return {"method": "duckdb", "seconds": round(time.perf_counter() - t, 3),
            "totals": {f"{c}|{s}": round(v, 2) for c, s, v in rows}}


def compare(path, out_json):
    """Hər üsulu ayrı Python prosesində işlədir ki, maksimum yaddaş (ru_maxrss) bir-birinə qarışmasın."""
    results = {}
    for method in ("stream", "pandas", "duckdb"):
        runs = []
        for _ in range(3):
            t = time.perf_counter()
            p = subprocess.run([sys.executable, __file__, method, path], capture_output=True, text=True, check=True)
            wall = time.perf_counter() - t
            r = json.loads(p.stdout)
            r["wall_with_startup_s"] = round(wall, 3)
            runs.append(r)
        # ru_maxrss: bu ana prosesin indiyə qədərki uşaqlarının ən böyüyü — ona görə hər üsul öz proses qrupunda ölçülür
        peak = int(subprocess.run([sys.executable, "-c",
                                   f"import subprocess,sys,resource;subprocess.run([sys.executable,{__file__!r},{method!r},{path!r}],capture_output=True);"
                                   "print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)"],
                                  capture_output=True, text=True, check=True).stdout)
        results[method] = {"seconds_runs": [r["seconds"] for r in runs],
                           "seconds_avg": round(sum(r["seconds"] for r in runs) / 3, 3),
                           "peak_rss_mb": round(peak / 1024, 1),
                           "tracemalloc_peak_mb": runs[0].get("tracemalloc_peak_mb"),
                           "totals": runs[0]["totals"]}
    base = results["stream"]["totals"]
    diffs = {}
    for m in ("pandas", "duckdb"):
        d = {k: round(results[m]["totals"][k] - base[k], 6) for k in base if abs(results[m]["totals"][k] - base[k]) > 1e-9}
        diffs[m] = d
    results["max_abs_diff_vs_generator"] = {m: max((abs(v) for v in d.values()), default=0.0) for m, d in diffs.items()}
    results["groups"] = len(base)
    results["grand_total"] = round(sum(base.values()), 2)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    return {k: v for k, v in results.items() if k != "totals"}


# ───────────── 4. Formatlar ─────────────
def formats(path, out_dir):
    import pandas as pd, pyarrow as pa, pyarrow.parquet as pq, pyarrow.json as pj
    os.makedirs(out_dir, exist_ok=True)
    df = pd.read_csv(path, dtype={"amount": "string"})
    df["amount"] = df["amount"].str.replace(",", ".", regex=False).astype("float64")   # təmizlənmiş, tipli data
    table = pa.Table.from_pandas(df, preserve_index=False)
    targets = {
        "csv (mənbə)": (path, None, None),
        "jsonl": (f"{out_dir}/sales.jsonl",
                  lambda p: df.to_json(p, orient="records", lines=True, force_ascii=False),
                  "jsonl"),
        "parquet_snappy": (f"{out_dir}/sales_snappy.parquet",
                           lambda p: pq.write_table(table, p, compression="snappy"), "parquet"),
        "parquet_zstd": (f"{out_dir}/sales_zstd.parquet",
                         lambda p: pq.write_table(table, p, compression="zstd"), "parquet"),
    }

    def avg3(fn):
        ts = []
        for _ in range(3):
            t = time.perf_counter(); fn(); ts.append(time.perf_counter() - t)
        return round(sum(ts) / 3, 3), [round(x, 3) for x in ts]

    out = {}
    for name, (p, writer, kind) in targets.items():
        r = {}
        if writer:
            r["write_s_avg"], r["write_runs"] = avg3(lambda: writer(p))
        r["size_mb"] = round(os.path.getsize(p) / 2**20, 2)
        if kind == "parquet":
            r["read_all_s_avg"], _ = avg3(lambda: pq.read_table(p))
            r["read_amount_s_avg"], _ = avg3(lambda: pq.read_table(p, columns=["amount"]))
            md = pq.ParquetFile(p).metadata
            r["row_groups"] = md.num_row_groups
            st = md.row_group(0).column(3).statistics
            r["amount_rg0_min_max"] = [st.min, st.max] if st else None
        elif kind == "jsonl":
            r["read_all_s_avg"], _ = avg3(lambda: pj.read_json(p))
            r["read_amount_s_avg"], _ = avg3(lambda: pj.read_json(p).select(["amount"]))   # JSONL sütun seçə bilmir
        else:
            r["read_all_s_avg"], _ = avg3(lambda: pd.read_csv(p, dtype={"amount": "string"}))
            r["read_amount_s_avg"], _ = avg3(lambda: pd.read_csv(p, usecols=["amount"], dtype={"amount": "string"}))
        out[name] = r
    return out


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    res = {"stream": stream, "pandas": pandas_way, "duckdb": duckdb_way,
           "formats": formats, "compare": compare}[cmd](*args)
    print(json.dumps(res, ensure_ascii=False, indent=None if cmd in ("stream", "pandas", "duckdb") else 2))
