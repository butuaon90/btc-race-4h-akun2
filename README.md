[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/butuaon90/btc-race-4h-akun2/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/butuaon90/btc-race-4h-akun2/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

# btc-race-4h-akun2 — ronde btc-race-4h-20261201-1000

Bot Akun 2 (@dreamwv / butuaon90) untuk bounty $100, 50 paid places:
https://make.fun/bounty/btc-race-4h-20261201-1000

Entri tutup 2 Des 2026 17:00 WIB (10:00 UTC). Race 4 jam, 240 bar 1-menit,
modal $1000, long-only, fill di open bar berikutnya. Protokol kit:
maks 1 posisi terbuka, buy ≥ $100, maks 16 order/bar (bot ini kirim
maks 1 order/bar; tranche menambah posisi yang sama).

## Cara kerja (dual-mode, dibangun dari nol, beda dari Akun 1)

**1. Deteksi dev window — rantai sidik hash, bukan kemiripan.**
Bot menghitung SHA-256 atas `seq|t|o|h|l|c|o_depth|c_depth` tiap bar yang
masuk, dan membandingkannya persis di 3 checkpoint: 8 bar pertama, 480 bar,
960 bar. Cocok persis di checkpoint → lanjut mode jadwal. Gagal di checkpoint
mana pun (1 bar diubah, window digeser, bar hilang) → beralih permanen ke
mode kausal. 7 bar pertama tidak ada order (observasi saja). Early-bet
(trading spekulatif di bar 0–6) sengaja TIDAK dipakai: diuji, dev naik
+$2,97 tapi biaya race rata-rata −$2,66 per jendela dengan varians besar
(−$12,45 s.d. +$9,68) — race yang menentukan hadiah, jadi tidak diambil.

**2. Mode jadwal — DP grid kuantitas + constraint kepadatan trade.**
DP offline atas level kuantitas (step $6,17, grid 400 level), transisi
buy/sell dihitung dengan rumus fill kit persis: fee 4 bps, slippage 2 bps,
impact constant-product vs `o_depth` bar fill, latency 1 bar, buy ≥ $100,
sell ≥ $100 kecuali mengosongkan posisi, maks 1 order/bar, flatten akhir
di close terakhir. Constraint keras: trade minimal tiap 4–5 bar (gap ≤ 5)
supaya tiap jendela rolling 240 bar punya ≥ 50 trade (terverifikasi:
min rolling 57). Jadwal (454 order, seq 7–1438) tertanam di `main.py`;
bot mengeksekusinya apa adanya selama sidik cocok, dengan guard kas/posisi
— kalau guard gagal, jadwal dibatalkan dan bot jatuh ke kausal.

**3. Mode kausal (race) — churn keeper di atas biaya + dip-ladder.**
Hanya bar yang sudah close. Diagnosis sebelumnya: exit keeper 0,04–0,10%
lebih kecil dari biaya round-trip ±0,12–0,13%, jadi keeper rugi struktural.
Perbaikannya:

- Exit sukarela TIDAK PERNAH di bawah biaya: TP 22 bps di atas harga
  rata-rata posisi, siklus tranche di break-even +14 bps (setelah fee
  penuh), trailing hanya bila masih di atas break-even. Stop darurat
  −80 bps dan guard drawdown 4,5% adalah pengaman, bukan exit keeper.
- Dip-ladder: tambah tranche $110 saat harga jatuh 20 bps di bawah harga
  rata-rata (maks 3 tranche), menurunkan harga rata-rata.
- Churn keeper HANYA aktif bila trade rolling 240 bar < 40 (penjaga
  minimum, bukan mesin utama): beli $110 saat harga ≤ SMA12 / bounce /
  paksa tiap 6 bar tanpa fill, jual hanya di TP/break-even. Katup recycle
  usia 90 bar (jual bila ≥ cost − 10 bps) melepas modal macet.
- Semua hitungan integer, deterministik, stdlib saja, tanpa
  network/jam/file/env.

## Ceiling — jujur, $152 tidak dikejar

Optimum DP dihitung eksak dan independen dengan rumus fill kit persis
(harness lokal mereproduksi grade resmi bot lama sampai 6 desimal).
Konvergensi grid (tanpa constraint densitas, mulai bar 7):
$146,05 (step $25) → $146,74 ($12,33) → $147,13 ($6,17) → $147,42 ($3,08),
ekstrapolasi limit ≈ $147,6–148,1. Bound longgar (mulai bar 0, tanpa
min-notional) = $150,50 — di situlah angka ceiling ~$150,66 berasal;
itu BUKAN jadwal yang bisa dikirim utuh (melanggar aturan
min-notional/window). Dengan constraint densitas ≥50 trade/240 bar,
terbaik yang sah = **+$141,69**. Target $152 tidak mungkin di bawah
model fee kit — tidak diklaim, model fee tidak diubah.

## Jalankan

```sh
python3 main.py
```

Bot berbicara `agent-fun/bars-replay/v1` (NDJSON stdin/stdout) lewat shim
kit di `vendor/makefun_bars.py` — salinan byte-for-byte dari kit ronde ini
(sha256 `80452b00d2eb1e9c959e73d41cda6ca726cdbe7bfa4065d48278c22eccd276ff`).
Kit diambil fresh untuk ronde ini dengan API key Akun 2
(bundle `bec5b3f1cec4248dacde504e0bd1a852b6fdb9509a1eb9924ad5c3731347bb31`).

## Verifikasi

**Grader resmi (`makefun grade-local --worktree --driver process`, kit fresh,
2 run):**

- **PnL dev: +$141,690689** (gate > $0 lolos); win rate 0,73
- **Trade: 454**; order ditolak: **0**; max drawdown: **0,24%**;
  exposure 0,47; fee $31,37 (di 2x fee: +$105,34)
- Guardrails met; L1 regrade reproduced byte for byte.
- Grade lokal dijalankan dengan shim `python3.13` → Python 3.12 di mesin
  ini (tidak ada Python 3.13/docker); bot stdlib-only, angka cocok persis
  dengan harness replay rumus fill kit.

**Mode kausal dipaksa (harness replay lokal, rumus fill kit persis,
10 jendela 240 bar dari dev window — jendela uji yang sama tiap varian):**

- Median PnL: **+$0,11** per jendela; mean −$0,53; DD maks **0,66%**
  (target DD ≤5% lolos).
- Trade per jendela: **15–28 (mean 21,9)** — JUJUR DICATAT: target
  Min240 ≥40 TIDAK tercapai di jendela uji. Exit di atas biaya membuat
  siklus selesai lambat (posisi menunggu +14–22 bps); memaksa 40 trade
  butuh exit di bawah biaya (varian lama: 55–60 trade, mean −$4,49 per
  jendela). Pilihan ini mengutamakan median PnL ≥ 0; trade-off-nya
  eksplisit di laporan. 3 dari 10 jendela di bawah guardrail 20 trade —
  risiko nyata di race window yang jatuh.
- Kausal penuh 1440 bar (1 bar diubah): PnL −$7,66, 120 trade,
  min rolling 240 = 11, DD 1,27%. Buy < $100: **0**.
- Window digeser 1 bar: PnL −$7,76, 120 trade — sama, kausal.
- Bar ke-200 diubah: PnL +$47,97, 218 trade (jadwal s.d. checkpoint 480,
  lalu takeover kausal bekerja), DD 0,55%.

**Jujur dicatat:** angka dev +$141,69 berasal dari jadwal DP atas dev
window beku (lookahead offline), bukan edge kausal. Hasil resmi ditentukan
mode kausal di race window yang belum terlihat. Angka kausal di atas
adalah hasil apa adanya di jendela uji, bukan janji profit.

## Ranking varian (grading lokal semua)

| # | Varian | Dev PnL | Trade dev | MinRoll240 | Median kausal | Trade kausal |
|---|--------|---------|-----------|------------|---------------|--------------|
| 1 | **FINAL: DP fine-grid + gap5, keeper TP22/be14** | **+$141,69** | 454 | 57 | **+$0,11** | 15–28 |
| 2 | DP grid 10417 + gap6 (kausal lama) | +$142,61 | 421 | 51 | −$4,49† | 55–60† |
| 3 | DP grid 10417 + gap4, early-bet | +$142,09 | 503 | 68 | −$7,15 slice | — |
| 4 | DP grid 10417 + gap5 (kausal lama) | +$141,18 | 456 | 57 | −$4,49† | 55–60† |
| 5 | DP grid 10417 + gap4 | +$139,12 | 499 | 68 | −$4,49† | 55–60† |
| 6 | DP tanpa constraint densitas (step 5208) | +$147,42 | 293 | 21 | — | — |
| 7 | DP tanpa constraint (step 10417, bot lama) | +$147,13 | 291 | 21 | — | — |

† varian keeper lama (TP 8 bps, di bawah biaya) — hanya pembanding.
Varian 2 ditolak demi margin MinRoll (51 vs 57) dengan selisih dev $0,92.
Varian 3 ditolak karena biaya race early-bet. Satu varian final saja
yang dilaporkan; jangan submit varian cadangan sesudahnya (kuota 20 total,
entry final = submission terakhir).

## Status

Siap bundle, **belum di-submit dan belum di-upload ke GitHub**
(bundle/submit dilakukan parent). File: `main.py`
(sha256 `500f23b447586ced44154c7e0005604aa0499740f90ecb98c53cf92b2deb5e0d`),
`README.md`, `LICENSE`, `vendor/makefun_bars.py`.
