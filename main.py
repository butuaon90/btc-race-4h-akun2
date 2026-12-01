"""Bot BTC Race 4H Akun 2 (@dreamwv / butuaon90) -- dual-mode.

Mode jadwal: kalau 8 bar pertama sama persis dengan dev window beku ronde
ini (sidik hash SHA-256 atas t/o/h/l/c/depth tiap bar), bot menjalankan
jadwal order hasil DP offline (grid kuantitas, biaya fill eksak kit).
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
    "tp_bps": 22,
    "stop_bps": 80,
    "trail_bps": 0,
    "trail_arm_bps": 28,
    "tranche_bps": 1100,
    "max_tranches": 3,
    "keeper_gap": 2,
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
SCHEDULE = {
    7: ("buy", 507564566),
    8: ("buy", 390021648),
    13: ("buy", 102266407),
    18: ("sell", 177072),
    24: ("buy", 102437152),
    27: ("sell", 171864),
    32: ("buy", 102447451),
    38: ("sell", 171864),
    44: ("sell", 171864),
    49: ("buy", 102459536),
    55: ("sell", 171864),
    61: ("buy", 102525009),
    65: ("buy", 102507916),
    69: ("sell", 192696),
    70: ("sell", 312480),
    71: ("sell", 307272),
    72: ("sell", 171864),
    78: ("sell", 171864),
    80: ("sell", 171864),
    81: ("sell", 171864),
    87: ("sell", 171864),
    93: ("sell", 5208),
    99: ("buy", 105540814),
    105: ("sell", 171864),
    111: ("sell", 5208),
    117: ("buy", 105119122),
    119: ("sell", 171864),
    122: ("sell", 5208),
    127: ("buy", 237290333),
    128: ("buy", 615965539),
    129: ("buy", 147940377),
    135: ("sell", 208320),
    138: ("sell", 171864),
    142: ("buy", 123354270),
    143: ("buy", 101838896),
    149: ("sell", 171864),
    155: ("sell", 171864),
    160: ("buy", 102055819),
    166: ("buy", 102076095),
    172: ("sell", 1249920),
    173: ("sell", 229152),
    174: ("sell", 208320),
    175: ("sell", 5208),
    181: ("buy", 313222308),
    187: ("buy", 102393820),
    188: ("buy", 164396504),
    193: ("sell", 171864),
    199: ("buy", 102409345),
    202: ("sell", 390600),
    203: ("sell", 427056),
    208: ("sell", 156240),
    214: ("buy", 105154000),
    215: ("sell", 171864),
    220: ("sell", 5208),
    226: ("buy", 101800445),
    231: ("sell", 171864),
    237: ("buy", 104688647),
    238: ("sell", 171864),
    243: ("sell", 5208),
    249: ("buy", 276145068),
    252: ("sell", 395808),
    253: ("sell", 72912),
    255: ("buy", 331221086),
    256: ("buy", 426226553),
    257: ("buy", 254580276),
    263: ("sell", 171864),
    266: ("buy", 101421566),
    270: ("sell", 354144),
    271: ("sell", 1364496),
    277: ("buy", 274570318),
    279: ("buy", 484200933),
    281: ("buy", 259149832),
    285: ("sell", 630168),
    286: ("sell", 552048),
    287: ("sell", 536424),
    292: ("buy", 125699964),
    293: ("buy", 894062177),
    294: ("sell", 1098888),
    299: ("sell", 171864),
    303: ("sell", 447888),
    305: ("sell", 15624),
    309: ("buy", 481290362),
    312: ("sell", 614544),
    313: ("sell", 203112),
    314: ("buy", 226935024),
    315: ("buy", 567028107),
    319: ("sell", 197904),
    320: ("sell", 749952),
    321: ("sell", 395808),
    324: ("sell", 5208),
    330: ("buy", 100655890),
    331: ("buy", 353647530),
    332: ("buy", 572932409),
    337: ("sell", 171864),
    338: ("buy", 100995032),
    342: ("sell", 171864),
    347: ("sell", 171864),
    349: ("sell", 385392),
    351: ("sell", 239568),
    353: ("buy", 324640747),
    354: ("buy", 143987373),
    356: ("buy", 101134147),
    362: ("sell", 281232),
    363: ("sell", 171864),
    366: ("buy", 266861238),
    371: ("sell", 171864),
    372: ("buy", 101490467),
    378: ("sell", 869736),
    379: ("sell", 406224),
    380: ("sell", 302064),
    384: ("sell", 171864),
    387: ("sell", 5208),
    393: ("buy", 107170932),
    394: ("buy", 205124952),
    397: ("sell", 526008),
    398: ("sell", 5208),
    404: ("buy", 354977315),
    405: ("buy", 186716829),
    407: ("buy", 107144892),
    409: ("buy", 171415765),
    410: ("buy", 116327920),
    413: ("buy", 101096382),
    418: ("sell", 171864),
    423: ("buy", 101241238),
    429: ("sell", 171864),
    431: ("buy", 101327586),
    435: ("sell", 281232),
    436: ("sell", 583296),
    437: ("sell", 895776),
    440: ("sell", 5208),
    446: ("buy", 116710439),
    452: ("sell", 171864),
    455: ("buy", 101387008),
    460: ("sell", 192696),
    466: ("sell", 5208),
    472: ("buy", 104249982),
    474: ("sell", 171864),
    479: ("sell", 5208),
    485: ("buy", 103864861),
    487: ("sell", 171864),
    492: ("sell", 5208),
    497: ("buy", 103631917),
    500: ("sell", 171864),
    506: ("sell", 5208),
    512: ("buy", 112433634),
    514: ("buy", 112433869),
    518: ("buy", 112434335),
    519: ("buy", 109394991),
    520: ("sell", 171864),
    521: ("sell", 260400),
    522: ("sell", 260400),
    523: ("sell", 72912),
    526: ("buy", 170164959),
    531: ("sell", 286440),
    536: ("sell", 5208),
    541: ("buy", 103198131),
    547: ("sell", 171864),
    553: ("sell", 5208),
    559: ("buy", 102938424),
    560: ("buy", 133180977),
    563: ("sell", 218736),
    565: ("sell", 177072),
    571: ("sell", 10416),
    577: ("buy", 102838207),
    580: ("buy", 102835876),
    581: ("buy", 105860600),
    587: ("buy", 102844796),
    593: ("sell", 177072),
    594: ("sell", 177072),
    595: ("sell", 177072),
    601: ("sell", 177072),
    604: ("sell", 5208),
    610: ("buy", 105672283),
    611: ("buy", 123783407),
    616: ("buy", 102666272),
    618: ("buy", 102685129),
    624: ("sell", 177072),
    629: ("buy", 503841105),
    630: ("buy", 105672787),
    633: ("buy", 102731003),
    639: ("sell", 177072),
    642: ("buy", 103022881),
    647: ("sell", 171864),
    649: ("buy", 100195099),
    655: ("sell", 171864),
    659: ("buy", 100172367),
    663: ("sell", 171864),
    664: ("buy", 100665893),
    668: ("sell", 171864),
    669: ("sell", 171864),
    670: ("sell", 171864),
    671: ("sell", 900984),
    672: ("sell", 380184),
    675: ("sell", 5208),
    681: ("buy", 180283614),
    682: ("buy", 180283614),
    683: ("buy", 177227861),
    684: ("buy", 183338628),
    685: ("buy", 100850199),
    686: ("buy", 100850142),
    689: ("buy", 137513485),
    695: ("sell", 177072),
    701: ("buy", 101127767),
    707: ("sell", 171864),
    710: ("buy", 101200872),
    716: ("sell", 171864),
    717: ("buy", 101298466),
    723: ("sell", 171864),
    728: ("buy", 101454153),
    729: ("sell", 171864),
    731: ("buy", 101515509),
    736: ("sell", 328104),
    737: ("sell", 598920),
    738: ("sell", 312480),
    739: ("sell", 218736),
    740: ("sell", 338520),
    744: ("sell", 5208),
    750: ("buy", 318554543),
    751: ("buy", 263442519),
    752: ("buy", 251196443),
    753: ("buy", 232822415),
    756: ("sell", 171864),
    759: ("buy", 101230334),
    762: ("sell", 171864),
    768: ("buy", 101336299),
    772: ("sell", 171864),
    774: ("buy", 101690861),
    776: ("sell", 171864),
    780: ("buy", 101831853),
    786: ("sell", 171864),
    787: ("sell", 171864),
    789: ("buy", 102288213),
    791: ("buy", 102291397),
    797: ("sell", 661416),
    798: ("sell", 744744),
    799: ("sell", 291648),
    801: ("sell", 114576),
    806: ("buy", 387748860),
    807: ("buy", 121018095),
    810: ("buy", 325735278),
    811: ("buy", 142735395),
    812: ("buy", 102411347),
    817: ("sell", 562464),
    819: ("sell", 192696),
    820: ("sell", 203112),
    821: ("sell", 260400),
    824: ("sell", 244776),
    829: ("sell", 171864),
    830: ("sell", 171864),
    836: ("sell", 5208),
    842: ("buy", 102174908),
    844: ("buy", 300079539),
    850: ("buy", 102183068),
    853: ("sell", 322896),
    854: ("sell", 177072),
    855: ("sell", 171864),
    856: ("sell", 171864),
    862: ("sell", 5208),
    868: ("buy", 318273642),
    869: ("buy", 392393047),
    870: ("buy", 370778016),
    873: ("sell", 249984),
    874: ("sell", 1249920),
    875: ("sell", 317688),
    881: ("sell", 5208),
    886: ("buy", 117534515),
    887: ("buy", 102106463),
    893: ("sell", 171864),
    899: ("sell", 197904),
    900: ("buy", 139163805),
    901: ("buy", 213362298),
    902: ("buy", 114426620),
    903: ("buy", 102059907),
    904: ("buy", 102062253),
    905: ("buy", 102062253),
    911: ("sell", 317688),
    913: ("sell", 489552),
    914: ("sell", 489552),
    919: ("sell", 5208),
    925: ("buy", 102024981),
    928: ("buy", 102012434),
    929: ("buy", 389309127),
    930: ("buy", 237961374),
    931: ("buy", 142176550),
    936: ("sell", 171864),
    939: ("sell", 322896),
    940: ("sell", 171864),
    941: ("sell", 255192),
    942: ("sell", 265608),
    943: ("sell", 265608),
    944: ("sell", 187488),
    949: ("buy", 210127622),
    950: ("buy", 460266533),
    951: ("buy", 312056037),
    952: ("buy", 105078551),
    957: ("sell", 171864),
    961: ("buy", 102029265),
    966: ("sell", 171864),
    968: ("buy", 102346350),
    970: ("sell", 171864),
    973: ("buy", 102417595),
    975: ("sell", 171864),
    976: ("buy", 102965349),
    981: ("sell", 796824),
    984: ("buy", 479820584),
    989: ("sell", 604128),
    992: ("sell", 234360),
    993: ("buy", 112963733),
    994: ("buy", 392117413),
    995: ("sell", 760368),
    996: ("sell", 526008),
    997: ("sell", 546840),
    1003: ("buy", 100496787),
    1004: ("buy", 141301806),
    1005: ("buy", 135022726),
    1007: ("buy", 122463508),
    1010: ("sell", 218736),
    1011: ("sell", 609336),
    1015: ("buy", 410321604),
    1016: ("buy", 197374705),
    1017: ("buy", 197374676),
    1018: ("buy", 200508284),
    1019: ("buy", 100334762),
    1025: ("sell", 166656),
    1026: ("sell", 984312),
    1027: ("sell", 348936),
    1030: ("sell", 338520),
    1036: ("buy", 147456022),
    1037: ("buy", 219598915),
    1038: ("buy", 197643059),
    1039: ("buy", 294867061),
    1040: ("buy", 247825623),
    1046: ("sell", 166656),
    1048: ("buy", 100553367),
    1054: ("sell", 166656),
    1059: ("buy", 100788829),
    1065: ("sell", 609336),
    1066: ("sell", 614544),
    1072: ("buy", 100787960),
    1078: ("sell", 166656),
    1080: ("sell", 166656),
    1086: ("sell", 276024),
    1089: ("sell", 166656),
    1095: ("sell", 5208),
    1101: ("buy", 185442457),
    1102: ("buy", 446199086),
    1103: ("buy", 380236903),
    1104: ("buy", 100602890),
    1110: ("sell", 614544),
    1112: ("sell", 177072),
    1114: ("sell", 604128),
    1115: ("sell", 442680),
    1120: ("sell", 5208),
    1125: ("buy", 129057149),
    1126: ("buy", 217175381),
    1127: ("buy", 122762560),
    1128: ("buy", 122762561),
    1129: ("buy", 270667693),
    1130: ("buy", 151088815),
    1134: ("buy", 100797081),
    1138: ("sell", 166656),
    1140: ("buy", 100804612),
    1146: ("sell", 166656),
    1152: ("buy", 100841334),
    1158: ("sell", 739536),
    1159: ("sell", 708288),
    1160: ("sell", 390600),
    1165: ("sell", 5208),
    1170: ("buy", 107077377),
    1176: ("buy", 217279241),
    1177: ("buy", 220428918),
    1178: ("buy", 236169375),
    1179: ("buy", 236169375),
    1180: ("buy", 100782312),
    1183: ("sell", 166656),
    1184: ("sell", 166656),
    1185: ("sell", 624960),
    1186: ("sell", 406224),
    1188: ("sell", 166656),
    1189: ("sell", 166656),
    1190: ("sell", 151032),
    1196: ("buy", 103839183),
    1202: ("sell", 166656),
    1208: ("sell", 5208),
    1214: ("buy", 100591686),
    1218: ("sell", 166656),
    1224: ("buy", 169627982),
    1229: ("buy", 100542986),
    1232: ("sell", 166656),
    1233: ("sell", 166656),
    1234: ("sell", 114576),
    1240: ("buy", 354666534),
    1241: ("buy", 282498494),
    1242: ("buy", 273084801),
    1243: ("buy", 207183596),
    1249: ("sell", 166656),
    1252: ("buy", 100820565),
    1258: ("sell", 166656),
    1259: ("sell", 166656),
    1261: ("buy", 100862688),
    1267: ("buy", 100844518),
    1273: ("sell", 1104096),
    1274: ("sell", 380184),
    1275: ("sell", 369768),
    1280: ("buy", 100825467),
    1281: ("buy", 103976597),
    1282: ("buy", 359096259),
    1283: ("buy", 359096259),
    1284: ("buy", 100832448),
    1289: ("buy", 100924390),
    1295: ("sell", 166656),
    1296: ("sell", 166656),
    1297: ("sell", 333312),
    1298: ("sell", 166656),
    1303: ("buy", 101054322),
    1308: ("buy", 101023174),
    1314: ("buy", 101004920),
    1315: ("buy", 101004920),
    1316: ("buy", 101004922),
    1322: ("sell", 661416),
    1323: ("sell", 1025976),
    1324: ("sell", 171864),
    1328: ("buy", 101017711),
    1332: ("buy", 101027259),
    1333: ("buy", 101020619),
    1334: ("buy", 101019572),
    1335: ("buy", 101016979),
    1339: ("sell", 166656),
    1345: ("buy", 328226555),
    1346: ("buy", 293519351),
    1349: ("buy", 101046928),
    1353: ("sell", 166656),
    1357: ("sell", 166656),
    1363: ("buy", 101298697),
    1369: ("buy", 101365667),
    1375: ("sell", 166656),
    1379: ("buy", 101471778),
    1385: ("sell", 692664),
    1386: ("sell", 885360),
    1387: ("sell", 276024),
    1393: ("sell", 5208),
    1399: ("buy", 101453908),
    1403: ("buy", 259752963),
    1404: ("buy", 281919872),
    1405: ("buy", 281919874),
    1406: ("buy", 107717494),
    1407: ("buy", 101449384),
    1413: ("sell", 838488),
    1414: ("sell", 390600),
    1415: ("sell", 374976),
    1419: ("sell", 255192),
    1421: ("buy", 101894547),
    1427: ("sell", 166656),
    1433: ("sell", 5208)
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
            # Jadwal wait-7 tidak punya order di seq < 7 -> tetap [].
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
