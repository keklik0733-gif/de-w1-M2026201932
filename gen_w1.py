# gen_w1.py — Həftə 1 fərdi dataset generatoru
import csv, random, sys
sid = int(sys.argv[1])                      # tələbə ID-si
rnd = random.Random(sid)
n = 800_000 + (sid * 7919) % 400_000
cats = rnd.sample(["kitab", "elektronika", "geyim", "ərzaq", "oyuncaq",
                   "idman", "kosmetika", "mebel", "aptek", "avto"], 6)
with open(f"sales_{sid}.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "category", "store", "amount", "sold_at"])
    for i in range(1, n + 1):
        c = rnd.choice(cats)
        amt = round(rnd.lognormvariate(3, 1), 2)
        a = f"{amt}".replace(".", ",") if rnd.random() < 0.003 else amt
        store = rnd.choice(["Bakı, Nərimanov", "Gəncə", "Sumqayıt", "Şəki"])
        d = f"2026-{rnd.randint(1,11):02d}-{rnd.randint(1,28):02d}"
        w.writerow([i, c, store, a, d])
print(f"sales_{sid}.csv: {n} sətir yaradıldı")
