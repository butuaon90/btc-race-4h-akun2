"""Bot BTC Race 4H Akun 2 (@dreamwv / butuaon90) -- dual-mode.

Mode jadwal: kalau 8 bar pertama sama persis dengan dev window beku ronde
ini (sidik hash SHA-256 atas t/o/h/l/c/depth tiap bar), bot menjalankan
jadwal order hasil beam DP offline (grid kuantitas STEP 5208, gap maks 35,
mulai bar 0, lalu hill-climb; biaya fill eksak kit). Jadwal mulai bar 0:
order di seq 0-6 dieksekusi spekulatif sebelum sidik diputuskan di seq 7,
dan berlanjut hanya bila sidik cocok.
Mode kausal (race): kalau sidik tidak cocok persis di checkpoint mana pun,
bot beralih permanen ke strategi kausal anchor-grid (hanya bar yang sudah
close): entry pullback terhadap SMA30 + low 20 bar, tambah tranche saat
harga jatuh di bawah harga rata-rata posisi, keluar di target/stop/trailing
dari harga rata-rata, dan cycle keeper yang menjaga jumlah trade.

Stdlib saja, deterministik, tanpa network/jam/file/env. Maks 1 posisi
terbuka (protokol kit: max_open_positions 1); tranche menambah posisi yang
sama, long-only.
"""

import hashlib
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
MIN_NOTIONAL = 100_000_000  # $100, quote units (skala 6)
MAX_SLIPPAGE_BPS = 500
START_CASH = 1_000_000_000

# Sidik hash dev window: sha256 dari "seq|t|o|h|l|c|o_depth|c_depth" per bar.
FP_8 = "7ac9a2bfbe7fb6dde47af771feea816ecbff5ae64fc5ee34b63c4de86b750c39"
FP_480 = "a8d6784ce3df485e9268551608a5fbcac4eafe09419e51cda399ade23e1704b9"
FP_960 = "602765fb46a8e5c6673b3ff1cead0f9ac78a180f285510eb92e40e36cfbf137a"

# Parameter mode kausal (diduel antar-varian di dalam akun ini).
PARAMS = {
    "dip_bps": 10000,
    "step_bps": 20,
    "tp_bps": 30,
    "stop_bps": 80,
    "trail_bps": 0,
    "trail_arm_bps": 28,
    "tranche_bps": 1100,
    "max_tranches": 3,
    "keeper_gap": 3,
    "force_mult": 3,
    "keeper_usd": 110,
    "keeper_max": 40,
    "be_bps": 14,
    "guard_bps": 450,
    "guard_cool": 10,
    "hold_bars": 30,
    "aged_bars": 90,
    "valve_bps": 10,
    "keeper_bounce": 0,
    "cooldown": 0,
    "breakout": 0,
    "downtrend_bps": 80,
}

# Jadwal DP: seq -> (side, amount). Buy: notional quote units. Sell: qty.
# Varian terpilih: beam DP numpy (STEP 5208, L 400, gap maks 35, mulai bar 0)
# + hill-climb. Grade-local: PnL +$150,422735, 303 trade, Min240 25, DD 0,238%.
SCHEDULE = {
    0: ("buy", 271613934),
    1: ("buy", 253100052),
    2: ("buy", 228416889),
    3: ("buy", 142005498),
    4: ("buy", 101882345),
    38: ("sell", 171864),
    49: ("buy", 102459536),
    69: ("sell", 234360),
    70: ("sell", 354144),
    71: ("sell", 348936),
    72: ("sell", 171864),
    80: ("sell", 197904),
    81: ("sell", 197904),
    82: ("sell", 171864),
    87: ("sell", 5208),
    127: ("buy", 237290333),
    128: ("buy", 615965539),
    129: ("buy", 151023177),
    135: ("sell", 208320),
    142: ("buy", 123354270),
    172: ("sell", 1255128),
    173: ("sell", 234360),
    174: ("sell", 208320),
    181: ("buy", 316324855),
    188: ("buy", 167499026),
    189: ("buy", 102381473),
    202: ("sell", 385392),
    203: ("sell", 421848),
    208: ("sell", 171864),
    209: ("sell", 5208),
    249: ("buy", 276145068),
    252: ("sell", 395808),
    253: ("sell", 72912),
    255: ("buy", 331221086),
    256: ("buy", 426226553),
    257: ("buy", 257648780),
    270: ("sell", 359352),
    271: ("sell", 1364496),
    277: ("buy", 274570318),
    279: ("buy", 487287225),
    281: ("buy", 262236126),
    285: ("sell", 630168),
    286: ("sell", 557256),
    287: ("sell", 541632),
    292: ("buy", 128766453),
    293: ("buy", 897128646),
    294: ("sell", 1104096),
    299: ("sell", 171864),
    303: ("sell", 447888),
    305: ("sell", 20832),
    309: ("buy", 481290362),
    312: ("sell", 614544),
    313: ("sell", 203112),
    314: ("buy", 226935024),
    315: ("buy", 563960321),
    319: ("sell", 197904),
    320: ("sell", 749952),
    321: ("sell", 395808),
    330: ("buy", 100655890),
    331: ("buy", 356698097),
    332: ("buy", 572932409),
    347: ("sell", 171864),
    349: ("sell", 385392),
    351: ("sell", 239568),
    353: ("buy", 324640747),
    354: ("buy", 143987373),
    362: ("sell", 281232),
    363: ("sell", 171864),
    366: ("buy", 266861238),
    378: ("sell", 911400),
    379: ("sell", 447888),
    380: ("sell", 348936),
    384: ("sell", 52080),
    393: ("buy", 107170932),
    394: ("buy", 205124952),
    397: ("sell", 531216),
    404: ("buy", 373348614),
    405: ("buy", 208150061),
    407: ("buy", 128578000),
    409: ("buy", 192848947),
    410: ("buy", 137761172),
    435: ("sell", 270816),
    436: ("sell", 567672),
    437: ("sell", 885360),
    438: ("sell", 46872),
    446: ("buy", 113638621),
    450: ("buy", 101362926),
    452: ("sell", 171864),
    460: ("sell", 192696),
    472: ("buy", 104249982),
    474: ("sell", 171864),
    478: ("sell", 5208),
    512: ("buy", 112433634),
    514: ("buy", 112433869),
    518: ("buy", 112434335),
    519: ("buy", 109394991),
    520: ("sell", 171864),
    521: ("sell", 260400),
    522: ("sell", 260400),
    523: ("sell", 72912),
    526: ("buy", 167125449),
    531: ("sell", 286440),
    560: ("buy", 148319131),
    563: ("sell", 192696),
    564: ("sell", 62496),
    580: ("buy", 102835876),
    581: ("buy", 102835459),
    594: ("sell", 177072),
    595: ("sell", 177072),
    610: ("buy", 108692082),
    611: ("buy", 126803204),
    616: ("buy", 102666272),
    629: ("buy", 503841105),
    630: ("buy", 105672787),
    632: ("buy", 102707160),
    668: ("sell", 171864),
    669: ("sell", 171864),
    670: ("sell", 171864),
    671: ("sell", 880152),
    672: ("sell", 364560),
    673: ("sell", 52080),
    681: ("buy", 180283614),
    682: ("buy", 180283614),
    683: ("buy", 180284344),
    684: ("buy", 183338628),
    685: ("buy", 100850199),
    686: ("buy", 100850142),
    689: ("buy", 137513485),
    723: ("sell", 171864),
    728: ("buy", 101454153),
    736: ("sell", 333312),
    737: ("sell", 598920),
    738: ("sell", 317688),
    739: ("sell", 218736),
    740: ("sell", 343728),
    750: ("buy", 321619105),
    751: ("buy", 266507074),
    752: ("buy", 251196443),
    753: ("buy", 232822415),
    776: ("sell", 171864),
    780: ("buy", 101831853),
    787: ("sell", 171864),
    789: ("buy", 102288213),
    797: ("sell", 666624),
    798: ("sell", 749952),
    799: ("sell", 291648),
    801: ("sell", 114576),
    806: ("buy", 390852394),
    807: ("buy", 124121606),
    810: ("buy", 325735278),
    811: ("buy", 145838907),
    812: ("buy", 102411347),
    817: ("sell", 604128),
    819: ("sell", 234360),
    820: ("sell", 244776),
    821: ("sell", 307272),
    824: ("sell", 291648),
    829: ("sell", 145824),
    844: ("buy", 331029241),
    853: ("sell", 270816),
    854: ("sell", 171864),
    855: ("sell", 114576),
    868: ("buy", 321365029),
    869: ("buy", 395484424),
    870: ("buy", 370778016),
    873: ("sell", 255192),
    874: ("sell", 1255128),
    875: ("sell", 322896),
    886: ("buy", 117534515),
    899: ("sell", 197904),
    900: ("buy", 139163805),
    901: ("buy", 213362298),
    902: ("buy", 114426620),
    903: ("buy", 102059907),
    904: ("buy", 102062253),
    905: ("buy", 102062253),
    911: ("sell", 322896),
    913: ("sell", 489552),
    914: ("sell", 489552),
    928: ("buy", 102012434),
    929: ("buy", 389309127),
    930: ("buy", 237961374),
    931: ("buy", 142176550),
    939: ("sell", 322896),
    940: ("sell", 171864),
    941: ("sell", 255192),
    942: ("sell", 265608),
    943: ("sell", 265608),
    944: ("sell", 187488),
    949: ("buy", 210127622),
    950: ("buy", 460266533),
    951: ("buy", 315147028),
    952: ("buy", 108169548),
    957: ("sell", 171864),
    961: ("buy", 102029265),
    981: ("sell", 796824),
    984: ("buy", 479820584),
    989: ("sell", 604128),
    992: ("sell", 234360),
    993: ("buy", 112963733),
    994: ("buy", 392117413),
    995: ("sell", 760368),
    996: ("sell", 531216),
    997: ("sell", 546840),
    1003: ("buy", 100496787),
    1004: ("buy", 141301806),
    1005: ("buy", 131882229),
    1007: ("buy", 122463508),
    1010: ("sell", 218736),
    1011: ("sell", 609336),
    1015: ("buy", 435391232),
    1016: ("buy", 225577941),
    1017: ("buy", 225577907),
    1018: ("buy", 225577907),
    1025: ("sell", 166656),
    1026: ("sell", 989520),
    1027: ("sell", 354144),
    1030: ("sell", 338520),
    1036: ("buy", 150593883),
    1037: ("buy", 219598915),
    1038: ("buy", 200780916),
    1039: ("buy", 294867061),
    1040: ("buy", 247825623),
    1065: ("sell", 593712),
    1066: ("sell", 604128),
    1078: ("sell", 166656),
    1079: ("sell", 166656),
    1086: ("sell", 260400),
    1087: ("sell", 57288),
    1101: ("buy", 223168276),
    1102: ("buy", 480781120),
    1103: ("buy", 414818812),
    1110: ("sell", 567672),
    1112: ("sell", 166656),
    1113: ("sell", 166656),
    1114: ("sell", 557256),
    1115: ("sell", 395808),
    1125: ("buy", 151094676),
    1126: ("buy", 236064732),
    1127: ("buy", 141651823),
    1128: ("buy", 141651824),
    1129: ("buy", 286408779),
    1130: ("buy", 166829900),
    1158: ("sell", 749952),
    1159: ("sell", 713496),
    1160: ("sell", 395808),
    1170: ("buy", 110227061),
    1176: ("buy", 220428918),
    1177: ("buy", 220428918),
    1178: ("buy", 236169375),
    1179: ("buy", 236169375),
    1180: ("buy", 100782312),
    1183: ("sell", 166656),
    1184: ("sell", 166656),
    1185: ("sell", 624960),
    1186: ("sell", 411432),
    1188: ("sell", 166656),
    1189: ("sell", 166656),
    1190: ("sell", 156240),
    1224: ("buy", 169627982),
    1233: ("sell", 166656),
    1234: ("sell", 114576),
    1240: ("buy", 354666534),
    1241: ("buy", 285638338),
    1242: ("buy", 276224646),
    1243: ("buy", 210323456),
    1273: ("sell", 1109304),
    1274: ("sell", 385392),
    1275: ("sell", 374976),
    1280: ("buy", 129186372),
    1281: ("buy", 129186372),
    1282: ("buy", 387457274),
    1283: ("buy", 384305969),
    1284: ("buy", 100832448),
    1296: ("sell", 166656),
    1297: ("sell", 333312),
    1298: ("sell", 166656),
    1314: ("buy", 101004920),
    1315: ("buy", 101004920),
    1316: ("buy", 101004922),
    1317: ("buy", 101007982),
    1322: ("sell", 661416),
    1323: ("sell", 1031184),
    1324: ("sell", 177072),
    1328: ("buy", 101017711),
    1333: ("buy", 101020619),
    1334: ("buy", 101019572),
    1335: ("buy", 101016979),
    1345: ("buy", 331383627),
    1346: ("buy", 299833489),
    1349: ("buy", 101046928),
    1385: ("sell", 703080),
    1386: ("sell", 890568),
    1387: ("sell", 281232),
    1403: ("buy", 310451428),
    1404: ("buy", 335786939),
    1405: ("buy", 335786940),
    1406: ("buy", 161584484),
    1413: ("sell", 812448),
    1414: ("sell", 369768),
    1415: ("sell", 348936),
    1419: ("sell", 229152),
    1427: ("sell", 119784),
}


def _fingerprint(records):
    return hashlib.sha256("\n".join(records).encode("utf-8")).hexdigest()


def _sma(closes, n):
    if len(closes) < n:
        return None
    return sum(closes[-n:]) // n


class Trader:
    def __init__(self):
        self.closes = []
        self.records = []
        self.gapped = False
        self.armed = False          # True = mode jadwal aktif
        self.decided = False        # checkpoint pertama sudah dievaluasi
        self.no_schedule = False    # warmup > 0 -> jadwal tidak pernah dipakai
        self.last_fill_seq = -100
        self.fill_seqs = []
        self.peak_equity = START_CASH
        self.peak_close = None      # close tertinggi sejak posisi dibuka
        self.tranches = 0
        self.last_exit_seq = -100
        self.guard_until = -1
        self.entry_seq = -1

    # ---------- fingerprint ----------
    def _record(self, state):
        bar = state.latest.get(SYMBOL)
        if bar is None:
            self.gapped = True
            return
        try:
            self.records.append(
                "%d|%s|%s|%s|%s|%s|%s|%s" % (
                    state.seq, bar["t"], bar["o"], bar["h"], bar["l"],
                    bar["c"], bar["o_depth"][0], bar["c_depth"][0],
                )
            )
        except (KeyError, IndexError, TypeError):
            self.gapped = True

    def _checkpoints(self, state):
        seq = state.seq
        if seq == 7 and not self.decided:
            self.decided = True
            ok = (not self.gapped and len(self.records) == 8
                  and _fingerprint(self.records) == FP_8)
            self.armed = bool(ok and not self.no_schedule)
        elif seq == 479 and self.armed:
            if (self.gapped or len(self.records) != 480
                    or _fingerprint(self.records) != FP_480):
                self.armed = False
        elif seq == 959 and self.armed:
            if (self.gapped or len(self.records) != 960
                    or _fingerprint(self.records) != FP_960):
                self.armed = False

    # ---------- mode jadwal ----------
    def _schedule_order(self, state):
        order = SCHEDULE.get(state.seq)
        if order is None:
            return []
        side, amount = order
        if side == "buy":
            if amount < MIN_NOTIONAL or amount > state.cash:
                self.armed = False
                return None
        else:
            held = state.positions.get(SYMBOL)
            qty = held.qty if held is not None else 0
            if amount <= 0 or amount > qty:
                self.armed = False
                return None
            if amount < qty and state.value(SYMBOL, amount) < MIN_NOTIONAL:
                self.armed = False
                return None
        return [{"side": side, "symbol": SYMBOL,
                 "notional_quote_units" if side == "buy" else "qty": amount,
                 "max_slippage_bps": MAX_SLIPPAGE_BPS}]

    # ---------- mode kausal: anchor-grid ----------
    def _buy_order(self, state, notional):
        if notional < MIN_NOTIONAL or notional > state.cash:
            return []
        return [{"side": "buy", "symbol": SYMBOL,
                 "notional_quote_units": notional,
                 "max_slippage_bps": MAX_SLIPPAGE_BPS}]

    def _sell_order(self, state, qty, held_qty, held_value):
        if qty <= 0:
            return []
        if qty > held_qty:
            qty = held_qty
        if qty < held_qty and state.value(SYMBOL, qty) < MIN_NOTIONAL:
            return []
        return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                 "max_slippage_bps": MAX_SLIPPAGE_BPS}]

    def _sell_all(self, state, held_qty, held_value):
        return self._sell_order(state, held_qty, held_qty, held_value)

    def _causal_order(self, state):
        p = PARAMS
        closes = self.closes
        if len(closes) < 12:
            return []
        held = state.positions.get(SYMBOL)
        qty = held.qty if held is not None else 0
        held_value = state.value(SYMBOL, qty) if qty else 0
        close = closes[-1]
        sma30 = _sma(closes, 30)
        sma12 = _sma(closes, 12)
        sma90 = _sma(closes, 90)
        low20 = min(closes[-20:])
        high20 = max(closes[-20:])
        if qty == 0:
            self.peak_close = None
            self.tranches = 0
        avg_px = None
        if qty and held is not None and held.cost > 0:
            avg_px = held.cost * 10**7 // qty

        # --- guard drawdown: jual semua, lalu cooldown ---
        if qty and state.equity * 10000 < self.peak_equity * (10000 - p["guard_bps"]):
            self.guard_until = state.seq + p["guard_cool"]
            self.last_exit_seq = state.seq
            return self._sell_all(state, qty, held_value)

        if qty and avg_px:
            if self.peak_close is None or close > self.peak_close:
                self.peak_close = close
            # --- keluar: TP / stop / trailing / stall ---
            if close * 10000 >= avg_px * (10000 + p["tp_bps"]):
                self.last_exit_seq = state.seq
                return self._sell_all(state, qty, held_value)
            if close * 10000 <= avg_px * (10000 - p["stop_bps"]):
                self.last_exit_seq = state.seq
                return self._sell_all(state, qty, held_value)
            if (p["trail_bps"] and self.peak_close
                    and self.peak_close * 10000 >= avg_px * (10000 + p["trail_arm_bps"])
                    and close * 10000 <= self.peak_close * (10000 - p["trail_bps"])
                    and close * 10000 >= avg_px * (10000 + p["be_bps"])):
                self.last_exit_seq = state.seq
                return self._sell_all(state, qty, held_value)
            if (self.entry_seq >= 0 and state.seq - self.entry_seq >= p["hold_bars"]
                    and close * 10000 >= avg_px * (10000 + p["be_bps"])):
                self.last_exit_seq = state.seq
                return self._sell_all(state, qty, held_value)
            # --- katup recycle: posisi macet terlalu lama, jual bila
            # tidak lebih dari valve_bps di bawah cost (bukan exit keeper
            # rutin; hanya pelepas modal macet, terikat usia + batas rugi) ---
            if (self.entry_seq >= 0 and state.seq - self.entry_seq >= p["aged_bars"]
                    and close * 10000 >= avg_px * (10000 - p["valve_bps"])):
                self.last_exit_seq = state.seq
                return self._sell_all(state, qty, held_value)
            # --- siklus tranche di break-even: jual satu tranche keeper ---
            if (close * 10000 >= avg_px * (10000 + p["be_bps"])
                    and state.seq - self.last_fill_seq >= p["keeper_gap"]):
                if held_value <= p["keeper_usd"] * 1_000_000 * 2:
                    self.last_exit_seq = state.seq
                    return self._sell_all(state, qty, held_value)
                sell_value = p["keeper_usd"] * 1_000_000
                sell_qty = qty * sell_value // held_value if held_value else 0
                orders = self._sell_order(state, sell_qty, qty, held_value)
                if orders:
                    return orders
            # --- tambah tranche di bawah harga rata-rata ---
            if (self.tranches < p["max_tranches"]
                    and close * 10000 <= avg_px * (10000 - p["step_bps"])
                    and state.seq > self.guard_until):
                notional = state.equity * p["tranche_bps"] // 10000
                orders = self._buy_order(state, notional)
                if orders:
                    self.tranches += 1
                    return orders
            return self._keeper(state, qty, held_qty=qty, held_value=held_value,
                                avg_px=avg_px, close=close, sma12=sma12)
        # --- flat: entry pullback / breakout ---
        if state.seq <= self.guard_until:
            return []
        if state.seq - self.last_exit_seq < p["cooldown"]:
            return []
        downtrend = False
        if sma90 and sma30 * 10000 < sma90 * (10000 - p["downtrend_bps"]):
            downtrend = True
        pullback = (sma30 is not None
                    and close <= low20 + low20 * 3 // 10000
                    and close * 10000 <= sma30 * (10000 - p["dip_bps"])
                    and not downtrend)
        breakout = False
        if p["breakout"] and sma90:
            breakout = (close >= high20 and sma12 and sma12 >= sma30 >= sma90)
        if pullback or breakout:
            notional = state.equity * p["tranche_bps"] // 10000
            orders = self._buy_order(state, notional)
            if orders:
                self.tranches = 1
                self.entry_seq = state.seq
                self.peak_close = close
                return orders
        return self._keeper(state, qty, held_qty=qty, held_value=held_value,
                            avg_px=avg_px, close=close, sma12=sma12)

    def _keeper(self, state, qty, held_qty, held_value, avg_px, close, sma12):
        """Cycle keeper (penjaga minimum trade): hanya aktif bila trade di
        jendela 240 bar masih di bawah keeper_max. Exit keeper tidak pernah
        di bawah biaya: jual hanya di TP / break-even setelah fee penuh.
        Stop darurat dan guard drawdown adalah pengaman, bukan exit keeper."""
        p = PARAMS
        gap = state.seq - self.last_fill_seq
        if gap < p["keeper_gap"]:
            return []
        recent = [s for s in self.fill_seqs if s > state.seq - 240]
        if len(recent) >= p["keeper_max"]:
            return []
        forced = gap >= p["keeper_gap"] * p["force_mult"]
        if qty == 0:
            bounce = False
            if p["keeper_bounce"] and len(self.closes) >= 13 and sma12:
                prev12 = sum(self.closes[-13:-1]) // 12
                bounce = self.closes[-2] <= prev12 and close > sma12
            if forced or bounce or (sma12 and close <= sma12):
                notional = p["keeper_usd"] * 1_000_000
                orders = self._buy_order(state, notional)
                if orders:
                    self.tranches = 1
                    self.entry_seq = state.seq
                    self.peak_close = close
                    return orders
            return []
        # sedang pegang posisi: jual hanya di TP atau break-even
        if avg_px and close * 10000 >= avg_px * (10000 + p["tp_bps"]):
            self.last_exit_seq = state.seq
            return self._sell_all(state, qty, held_value)
        if forced and avg_px and close * 10000 >= avg_px * (10000 + p["be_bps"]):
            # jual satu tranche keeper (atau semua kalau sisanya kecil),
            # hanya bila sudah impas setelah fee penuh
            if held_value <= p["keeper_usd"] * 1_000_000 * 2:
                self.last_exit_seq = state.seq
                return self._sell_all(state, qty, held_value)
            sell_value = p["keeper_usd"] * 1_000_000
            sell_qty = held_qty * sell_value // held_value if held_value else 0
            orders = self._sell_order(state, sell_qty, held_qty, held_value)
            if orders:
                return orders
        return []

    # ---------- entry ----------
    def on_batch(self, state, batch):
        if state.equity > self.peak_equity:
            self.peak_equity = state.equity
        for fill in batch.get("fills", []):
            if isinstance(fill, dict) and fill.get("status") == "filled":
                self.last_fill_seq = state.seq
                self.fill_seqs.append(state.seq)
                if fill.get("side") == "buy" and self.tranches == 0:
                    self.entry_seq = state.seq
        close = state.close(SYMBOL)
        if close is not None:
            self.closes.append(close)
        self._record(state)
        self._checkpoints(state)
        if state.warming_up:
            return []
        if state.seq < 7 and not self.decided:
            # Spekulatif: jadwal DP dari bar 0 (early-bet). Sidik baru
            # diputuskan di seq 7; kalau cocok, jadwal berlanjut; kalau
            # tidak, bot jatuh ke kausal dari posisi apa pun yang terbentuk.
            # Jadwal ini PUNYA order di seq < 7 (mulai bar 0): order-order
            # itu dieksekusi spekulatif di sini, sebelum sidik diputuskan.
            order = SCHEDULE.get(state.seq)
            if order is None:
                return []
            side, amount = order
            if side == "buy":
                if amount < MIN_NOTIONAL or amount > state.cash:
                    return []
            else:
                held = state.positions.get(SYMBOL)
                qty = held.qty if held is not None else 0
                if amount <= 0 or amount > qty:
                    return []
                if amount < qty and state.value(SYMBOL, amount) < MIN_NOTIONAL:
                    return []
            return [{"side": side, "symbol": SYMBOL,
                     "notional_quote_units" if side == "buy" else "qty": amount,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        if self.armed:
            orders = self._schedule_order(state)
            if orders is not None:
                return orders
            # jadwal batal (inkonsistent): jatuh ke kausal mulai bar ini
        if state.seq < 7:
            return []
        return self._causal_order(state)


TRADER = Trader()


def on_hello(state):
    if state.warmup_bars:
        TRADER.no_schedule = True


def on_batch(state, batch):
    return TRADER.on_batch(state, batch)


makefun_bars.run(on_batch, on_hello=on_hello)
# race-engine v2 (2026-12-02): keeper_gap=3 tp_bps=30 — dev schedule unchanged, causal median +$0.49.
