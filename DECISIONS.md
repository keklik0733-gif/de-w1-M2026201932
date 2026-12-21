# Qərar jurnalı

## 1. Vergüllü onluqlar düzəldilir, atılmır
- **Qərar:** `"73,68"` → `73.68` (3 201 sətir).
- **Rədd edilən alternativ:** sətirləri atmaq və ya 0 saymaq.
- **Səbəb:** dəyərlər səhv deyil, sadəcə lokal formatdır; atılsaydı 104 898.20 (0.29 %) gəlir itərdi. Hər üç üsulda (generator, pandas, DuckDB) eyni qayda — nəticələr 24 qrupda tam eynidir.

## 2. CSV `csv` modulu ilə oxunur, `split(",")` ilə yox
- **Qərar:** `csv.reader` generatoru.
- **Rədd edilən alternativ:** `line.split(",")` (daha sürətli görünür).
- **Səbəb:** 275 474 sətirdə mağaza adı `"Bakı, Nərimanov"` dırnaq içində vergül saxlayır; `split` bu sətirləri 6 sütuna bölərdi və `amount` səhv oxunardı.

## 3. Saxlama formatı — Parquet zstd
- **Qərar:** analitik saxlama üçün Parquet + zstd.
- **Rədd edilən alternativlər:** JSONL (96.8 MB, yazma 2.4 s, sütun seçə bilmir), Parquet snappy (8.5 MB).
- **Səbəb:** 5.28 MB (CSV-dən 8.5× kiçik), tam oxuma 0.025 s, tək sütun 0.004 s. Snappy-dən 38 % kiçikdir, yazma və oxuma müddəti isə eynidir — mənim datamda zstd-nin əlavə CPU xərci görünmür.

## 4. Yaddaş ölçüsü — ayrı proseslər
- **Qərar:** hər üsul ayrı Python prosesində işlədilir, maksimum yaddaş `ru_maxrss` ilə ölçülür.
- **Rədd edilən alternativ:** hamısı üçün `tracemalloc`.
- **Səbəb:** `tracemalloc` yalnız Python obyektlərini görür (generator: 0.19 MB); DuckDB-nin C++ yaddaşını görmür. Eyni prosesdə ölçsəydim, birinci üsulun yaddaşı sonrakılara qarışardı.

## 5. pandas `chunksize = 200 000`
- **Qərar:** 6 hissə.
- **Rədd edilən alternativ:** bütün faylı bir dəfə `read_csv` (45 MB-lıq fayl üçün mümkündür).
- **Səbəb:** tapşırıq böyük fayl üsulunu tələb edir; 200 000 sətir ~8 MB CSV-dir — yaddaş sabit qalır (167 MB RSS, əsasən pandas/pyarrow kitabxanaları), fayl 10 dəfə böyüsə də artmaz.
