# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }
import genlayer as gl
from genlayer.storage import TreeMap
from datetime import datetime, timezone
import json
import re


def require(ok):
    if not ok:
        raise gl.vm.UserError("Invalid hour or duplicate report")


def cents(value):
    # Reject unsupported precision instead of silently rounding a price.
    m = re.fullmatch(r"([0-9]{1,9})(?:\.([0-9]{1,2})0*)?", str(value))
    if not m:
        raise ValueError()
    n = int(m[1])*100 + int((m[2] or "").ljust(2, "0"))
    if not n:
        raise ValueError()
    return n


def urls(t):
    def iso(s):
        return datetime.fromtimestamp(s, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return [
        f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600&start={iso(t)}&end={iso(t+3600)}",
        f"https://www.bitstamp.net/api/v2/ohlc/btcusd/?step=3600&limit=1&start={t}&end={t+3599}",
        f"https://api-pub.bitfinex.com/v2/candles/trade:1h:tBTCUSD/hist?start={t*1000}&end={(t+3600)*1000-1}&limit=1"
    ]


HEADERS = {"User-Agent":"QuorumPrice/1.0", "Accept":"application/json"}


def price(i, body, t):
    if i == 1:
        if body["data"]["pair"] != "BTC/USD":
            raise ValueError()
        rows = body["data"]["ohlc"]
        matches = [(r["low"], r["close"], r["high"]) for r in rows if r["timestamp"] == str(t)]
    else:
        stamp = t if i == 0 else t*1000
        matches = [(r[1], r[4], r[2]) if i == 0 else (r[4], r[2], r[3]) for r in body
                   if type(r) is list and len(r) == 6 and type(r[0]) is int and r[0] == stamp]
    if len(matches) != 1:
        raise ValueError()
    low, close, high = map(cents, matches[0])
    if not low <= close <= high:
        raise ValueError()
    return close


def observe(t):
    values = []
    for i, url in enumerate(urls(t)):
        try:
            r = gl.nondet.web.get(url, headers=HEADERS)
            if r.status != 200:
                raise ValueError()
            values.append(price(i, json.loads(r.body.decode(), parse_float=str), t))
        except Exception:
            values.append(None)
    return json.dumps(values)


def aggregate(values):
    a = sorted(x for x in values if x is not None)
    if len(a) < 2:
        return "INSUFFICIENT", None
    # Spread measured against lower price. Reject competing two-source clusters.
    if (a[-1]-a[0])*200 <= a[0]:
        return "FULL" if len(a)==3 else "PAIR", (a[0]+a[1])//2 if len(a)==2 else a[1]
    pairs = [(x+y)//2 for x,y in zip(a,a[1:]) if (y-x)*200 <= x]
    if len(pairs)==1:
        return "PAIR", pairs[0]
    return ("AMBIGUOUS" if pairs else "DIVERGENT"), None


class QuorumPrice(gl.contract.Contract):
    reports: TreeMap[str,str]

    def __init__(self):
        pass

    @gl.public.write
    def record(self, hour: str, nonce: str) -> dict:
        require(re.fullmatch("[0-9]{10}", hour) and re.fullmatch("[a-z0-9]{1,32}", nonce))
        t = int(hour)
        require(t % 3600 == 0 and t+7200 <= int(datetime.now(timezone.utc).timestamp()))
        key = str(gl.message.sender_address).lower()+"-"+nonce
        require(key not in self.reports)
        values = json.loads(gl.eq_principle.strict_eq(lambda: observe(t)))
        verdict, value = aggregate(values)
        report = dict(key=key, hour=hour, sources=urls(t), closes_cents=values,
                      verdict=verdict, btc_usd_cents=value)
        report["venues"] = ["coinbase", "bitstamp", "bitfinex"]
        report["used"] = [name for name, x in zip(report["venues"], values)
                          if x is not None and value is not None and any(
                              y is not None and abs(x-y)*200 <= min(x,y)
                              for j,y in enumerate(values) if report["venues"][j] != name)]
        self.reports[key] = json.dumps(report)
        return report

    @gl.public.view
    def get_report(self, key: str) -> dict:
        return json.loads(self.reports[key]) if key in self.reports else {}

