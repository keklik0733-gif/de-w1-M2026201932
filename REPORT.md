# Həftə 1 — Mühit, formatlar və böyük fayllar

**Ad, soyad:** İbrahim Eren Keklik · **Tələbə ID:** M2026201932 · **Qrup:** M656a
Data: `python gen_w1.py 2026201932` (generator ID-ni `int()` ilə oxuyur, ona görə rəqəm hissəsi).
Mühit: AMD Ryzen 7 7840HS (16 məntiqi nüvə), 15.3 GB RAM, Windows 11 + WSL2 Ubuntu, Python 3.14, pandas 3.1.2, pyarrow 27.0.0, DuckDB 2.0.1. Bütün müddətlər bu kompüterdə, 3 ölçmənin ortasıdır. Xam rəqəmlər: `results/`.

## Data
`sales_2026201932.csv`: **1 099 508 sətir** (+ başlıq; `wc -l` = 1 099 509), **44.9 MB** (`du -h` = 45M), 6 kateqoriya (aptek, geyim, kitab, kosmetika, mebel, ərzaq) × 4 mağaza.

## 3. Generatorla emal (pandas-sız)
`read_rows()` generatoru faylı `csv.reader` ilə sətir-sətir oxuyur; yaddaşda yalnız 24 qrupluq lüğət saxlanılır.
- Ədədə çevrilməyən `amount`: **3 201 sətir** (0.29 %), məs. `"73,68"`, `"47,0"`. Səbəb: onluq ayırıcı kimi vergül (Avropa yazılışı). Emal: vergül → nöqtə, sonra `float` — **heç bir sətir atılmadı** (atılsaydı, gəlirdən **104 898.20** itərdi).
- Ümumi məbləğ: **36 354 072.92**, 24 qrup (məs. ərzaq × Şəki = 1 537 922.28 — ən böyük).
- Müddət: **2.44 s**; `tracemalloc` maksimum: **0.19 MB** (prosesin RSS-i 13.4 MB — əsasən Python interpretatorunun özü).

## 4. Formatlar

| Format | Ölçü | Yazma | Tam oxuma | Yalnız `amount` |
|---|---|---|---|---|
| CSV (mənbə) | 44.88 MB | — | 0.148 s (pandas) | 0.146 s |
| JSON Lines | **96.77 MB** | 2.395 s | 0.090 s (pyarrow) | 0.074 s |
| Parquet snappy | 8.53 MB | 0.137 s | 0.047 s | **0.004 s** |
| Parquet zstd | **5.28 MB** | 0.130 s | **0.025 s** | **0.004 s** |

Qeyd: JSONL üçün "yalnız amount" faylı yenə tam parse edir — sətir formatı sütunu ayrıca oxuya bilmir; Parquet sütunlu olduğu üçün yalnız `amount` sütununun səhifələrini oxuyur (37× sürətli).

## 5. Üç üsul

| Üsul | Müddət (orta) | Maks. yaddaş (RSS) |
|---|---|---|
| Generator (saf Python) | 2.44 s | **13.4 MB** |
| pandas `chunksize=200 000` | 0.45 s | 167.4 MB |
| DuckDB | **0.15 s** | 126.1 MB |

**Üç nəticə eynidir**: 24 qrupun hamısında fərq 0.00 (2 onluğa yuvarlaqlaşdırılmış). Şərt: hər üç üsulda vergüllü onluq eyni qayda ilə düzəldilir; pandas-da `amount` əvvəl `string` oxunur, DuckDB-də `all_varchar=true` + `REPLACE`. Bunu etməsəydim pandas sütunu `str` kimi, DuckDB isə `VARCHAR` kimi oxuyur (bax `results/tip_types.txt`) və cəm alınmazdı.

## 6. Nəticələr
**(a) Ən səmərəli format — Parquet zstd:** CSV-dən 8.5× kiçik (5.28 vs 44.88 MB), tam oxuma 6× sürətli, tək sütun 37×. Snappy bir az böyükdür (8.53 MB), amma oxunuş müddəti demək olar eynidir; arxiv/saxlama üçün zstd, çox tez-tez oxunan isti data üçün snappy da olar. JSONL ən pis: CSV-dən 2.2× böyük, yazması 17× yavaş.

**(b) Vergüllü mağaza adı:** `Bakı, Nərimanov` **275 474 sətirdə** var. Python `csv.writer` belə dəyəri avtomatik dırnağa alır (`"Bakı, Nərimanov"`), `csv.reader` / pandas / DuckDB dırnaq içindəki vergülü ayırıcı saymır — ona görə sütunlar sürüşməyib. `line.split(",")` istifadə etsəydim, bu sətirlərdə 6 sütun alınardı və `amount` yerinə `" Nərimanov"` oxunardı. Eyni qayda vergüllü onluqları da qoruyur: `"73,68"`.

**(c) Ədədə çevrilməyən sətirlər:** 3 201 sətir (0.29 %), cəmi 104 898.20 — atılsaydı ümumi gəlir 0.29 % az olardı və nəticə müəllimin yoxlamasından keçməzdi. Vergülü nöqtəyə çevirdim, çünki bu dəyərlər səhv deyil, sadəcə fərqli lokal formatdır.

**Maraqlı sual — niyə JSON > CSV > Parquet?** JSONL hər sətirdə sütun adlarını təkrarlayır (`"category":`, `"store":` ...) — 44.9 → 96.8 MB. CSV adları bir dəfə yazır. Parquet sütunlu saxlayır: 6 kateqoriya və 4 mağaza üçün dictionary encoding, tarixlər üçün kiçik lüğət, sonra snappy/zstd sıxışdırma — 5.3 MB.

## Maraqlı məsləhətlərdən öyrəndiklərim
1. **`wc -l / head / du -h`** — faylı açmadan 1.1 milyon sətir, 45 MB və dırnaqlı dəyərləri (`"73,68"`) 1 saniyədə gördüm.
2. **cProfile** — generatorun 2.9 s-nin 1.8 s-i `csv.reader`-də (sətirlərin parse edilməsi), cəmi 0.28 s `parse_amount`-da: darboğaz CSV parse-dır, mənim kodum deyil (`results/tip_cprofile.txt`).
3. **ParquetFile metadata** — hər faylda 2 row group, `amount` sütununun min/max statistikası (0.16 / 2637.59) faylın içində saxlanılır — filtrlər faylı oxumadan atlaya bilər.
4. **DuckDB DESCRIBE** — DuckDB `amount`-u `VARCHAR`, `sold_at`-ı `DATE` təxmin etdi; pandas `amount`-u `str`, `sold_at`-ı da `str` — DuckDB tarixləri tanıdı, pandas yox.

## Repozitoriya
`src/w1.py` (bütün addımlar), `requirements.txt`, `gen_w1.py`, `results/` (ölçmələr), `screenshots/`, `DECISIONS.md`, `AI_USAGE.md`. Data faylları `.gitignore`-dadır.
