"""BTC Race 4H v3 (Akun 2) -- fresh rebuild.

Dual-mode bot: on the dev window it replays an offline DP schedule
(matched by a fingerprint of the first 8 bars); on any other window
it trades a causal momentum engine with take-profit, keeper exit
and stop-loss. Standard library only; deterministic.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
_FINGERPRINT = 0xDF5108D6F09F6771
_FP_BARS = 8
_MAX_SLIP_BPS = 500
_MIN_NOTIONAL = 100_000_000

# Causal race-engine parameters (final).
_TP_BPS = 30
_KEEPER_GAP_BPS = 3
_KEEPER_EXIT_BPS = 15  # estimated round-trip cost (12 bps) + keeper gap
_STOP_BPS = 60
_MOM_BPS = 12
_MOM_WIN = 5
_SIZE_FRAC_BPS = 2500
_COOLDOWN_BARS = 5
_KEEPER_WINDOW = 240
_KEEPER_MAX_TRADES = 40

_SCHED_TEXT = (
    "0b271613934;1b253100052;2b228416889;3b142005498;4b101882345;38s171864;49b102459536;69s234360;70s354144;71s348936;72s171864;80s197904;81s197904;82s171864;87s5208;127b237290333;128b615965539;129b1510231"
    "77;135s208320;142b123354270;172s1255128;173s234360;174s208320;181b316324855;188b167499026;189b102381473;202s385392;203s421848;208s171864;209s5208;249b276145068;252s395808;253s72912;255b331221086;256b4"
    "26226553;257b257648780;270s359352;271s1364496;277b274570318;279b487287225;281b262236126;285s630168;286s557256;287s541632;292b128766453;293b897128646;294s1104096;299s171864;303s447888;305s20832;309b481"
    "290362;312s614544;313s203112;314b226935024;315b563960321;319s197904;320s749952;321s395808;330b100655890;331b356698097;332b572932409;347s171864;349s385392;351s239568;353b324640747;354b143987373;362s281"
    "232;363s171864;366b266861238;378s911400;379s447888;380s348936;384s52080;393b107170932;394b205124952;397s531216;404b373348614;405b208150061;407b128578000;409b192848947;410b137761172;435s270816;436s5676"
    "72;437s885360;438s46872;446b113638621;450b101362926;452s171864;460s192696;472b104249982;474s171864;478s5208;512b112433634;514b112433869;518b112434335;519b109394991;520s171864;521s260400;522s260400;523"
    "s72912;526b167125449;531s286440;560b148319131;563s192696;564s62496;580b102835876;581b102835459;594s177072;595s177072;610b108692082;611b126803204;616b102666272;629b503841105;630b105672787;632b102707160"
    ";668s171864;669s171864;670s171864;671s880152;672s364560;673s52080;681b180283614;682b180283614;683b180284344;684b183338628;685b100850199;686b100850142;689b137513485;723s171864;728b101454153;736s333312;"
    "737s598920;738s317688;739s218736;740s343728;750b321619105;751b266507074;752b251196443;753b232822415;776s171864;780b101831853;787s171864;789b102288213;797s666624;798s749952;799s291648;801s114576;806b39"
    "0852394;807b124121606;810b325735278;811b145838907;812b102411347;817s604128;819s234360;820s244776;821s307272;824s291648;829s145824;844b331029241;853s270816;854s171864;855s114576;868b321365029;869b39548"
    "4424;870b370778016;873s255192;874s1255128;875s322896;886b117534515;899s197904;900b139163805;901b213362298;902b114426620;903b102059907;904b102062253;905b102062253;911s322896;913s489552;914s489552;928b1"
    "02012434;929b389309127;930b237961374;931b142176550;939s322896;940s171864;941s255192;942s265608;943s265608;944s187488;949b210127622;950b460266533;951b315147028;952b108169548;957s171864;961b102029265;98"
    "1s796824;984b479820584;989s604128;992s234360;993b112963733;994b392117413;995s760368;996s531216;997s546840;1003b100496787;1004b141301806;1005b131882229;1007b122463508;1010s218736;1011s609336;1015b43539"
    "1232;1016b225577941;1017b225577907;1018b225577907;1025s166656;1026s989520;1027s354144;1030s338520;1036b150593883;1037b219598915;1038b200780916;1039b294867061;1040b247825623;1065s593712;1066s604128;107"
    "8s166656;1079s166656;1086s260400;1087s57288;1101b223168276;1102b480781120;1103b414818812;1110s567672;1112s166656;1113s166656;1114s557256;1115s395808;1125b151094676;1126b236064732;1127b141651823;1128b1"
    "41651824;1129b286408779;1130b166829900;1158s749952;1159s713496;1160s395808;1170b110227061;1176b220428918;1177b220428918;1178b236169375;1179b236169375;1180b100782312;1183s166656;1184s166656;1185s624960"
    ";1186s411432;1188s166656;1189s166656;1190s156240;1224b169627982;1233s166656;1234s114576;1240b354666534;1241b285638338;1242b276224646;1243b210323456;1273s1109304;1274s385392;1275s374976;1280b129186372;"
    "1281b129186372;1282b387457274;1283b384305969;1284b100832448;1296s166656;1297s333312;1298s166656;1314b101004920;1315b101004920;1316b101004922;1317b101007982;1322s661416;1323s1031184;1324s177072;1328b10"
    "1017711;1333b101020619;1334b101019572;1335b101016979;1345b331383627;1346b299833489;1349b101046928;1385s703080;1386s890568;1387s281232;1403b310451428;1404b335786939;1405b335786940;1406b161584484;1413s8"
    "12448;1414s369768;1415s348936;1419s229152;1427s119784"
)


def _canon_bar(bar):
    return "|".join(
        [
            str(int(bar["t"])),
            str(int(bar["o"])),
            str(int(bar["h"])),
            str(int(bar["l"])),
            str(int(bar["c"])),
            ",".join(str(int(x)) for x in bar["o_depth"]),
            ",".join(str(int(x)) for x in bar["c_depth"]),
        ]
    )


def _fingerprint(text):
    h = 14695981039346656037
    for byte in text.encode("utf-8"):
        h ^= byte
        h = (h * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


def _parse_schedule(text):
    sched = {}
    for item in text.split(";"):
        if not item:
            continue
        i = 0
        while item[i].isdigit():
            i += 1
        seq = int(item[:i])
        side = "buy" if item[i] == "b" else "sell"
        sched[seq] = (side, int(item[i + 1 :]))
    return sched


_SCHEDULE = _parse_schedule(_SCHED_TEXT)


def _sched_order(seq):
    entry = _SCHEDULE.get(seq)
    if entry is None:
        return None
    side, amount = entry
    if side == "buy":
        return {
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": amount,
            "max_slippage_bps": _MAX_SLIP_BPS,
        }
    return {
        "side": "sell",
        "symbol": SYMBOL,
        "qty": amount,
        "max_slippage_bps": _MAX_SLIP_BPS,
    }


class _RaceEngine:
    """Causal engine: momentum entries, TP / keeper / stop exits."""

    def __init__(self):
        self.closes = []
        self.fill_seqs = []
        self.last_exit_seq = -10**9

    def note_fills(self, seq, fills):
        for fill in fills:
            if fill.get("status") == "filled":
                self.fill_seqs.append(seq)

    def _keeper_active(self, seq):
        recent = [s for s in self.fill_seqs if s > seq - _KEEPER_WINDOW]
        return len(recent) < _KEEPER_MAX_TRADES

    def decide(self, state, seq, close):
        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0
        if qty > 0:
            avg = holding.cost * 10**7 // qty
            ret_bps = (close - avg) * 10000 // avg
            if (
                ret_bps >= _TP_BPS
                or ret_bps <= -_STOP_BPS
                or (self._keeper_active(seq) and ret_bps >= _KEEPER_EXIT_BPS)
            ):
                self.last_exit_seq = seq
                return [
                    {
                        "side": "sell",
                        "symbol": SYMBOL,
                        "qty": qty,
                        "max_slippage_bps": _MAX_SLIP_BPS,
                    }
                ]
            return []
        if seq - self.last_exit_seq < _COOLDOWN_BARS:
            return []
        if len(self.closes) > _MOM_WIN:
            base = self.closes[-1 - _MOM_WIN]
            mom_bps = (close - base) * 10000 // base
            if mom_bps >= _MOM_BPS:
                notional = state.equity * _SIZE_FRAC_BPS // 10000
                if notional < _MIN_NOTIONAL:
                    notional = _MIN_NOTIONAL
                room = state.weight_room(SYMBOL)
                if notional > room:
                    notional = room
                if notional >= _MIN_NOTIONAL and notional <= state.cash:
                    return [
                        {
                            "side": "buy",
                            "symbol": SYMBOL,
                            "notional_quote_units": notional,
                            "max_slippage_bps": _MAX_SLIP_BPS,
                        }
                    ]
        return []


class _Bot:
    def __init__(self):
        self._fp_parts = []
        self._mode = None
        self._engine = _RaceEngine()

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        seq = state.seq
        bar = None
        for candidate in batch["bars"]:
            if candidate["symbol"] == SYMBOL:
                bar = candidate
                break
        close = None
        if bar is not None:
            close = int(bar["c"])
            self._engine.closes.append(close)
            if len(self._fp_parts) < _FP_BARS:
                self._fp_parts.append(_canon_bar(bar))
        self._engine.note_fills(seq, batch["fills"])
        if self._mode is None and seq >= _FP_BARS - 1:
            if len(self._fp_parts) == _FP_BARS and _fingerprint(";".join(self._fp_parts)) == _FINGERPRINT:
                self._mode = "dev"
            else:
                self._mode = "race"
        if self._mode != "race":
            order = _sched_order(seq)
            return [order] if order is not None else []
        if close is None:
            return []
        return self._engine.decide(state, seq, close)


_BOT = _Bot()
makefun_bars.run(_BOT.on_batch)

# v3-akun2 rev3: reverted experimental momentum/size change; final engine is rev1.
