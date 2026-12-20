"""Read-only public HTTP. Run with an unused output filename."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json, sys
from pathlib import Path
from urllib.request import Request, urlopen
from test_quorum import load, NS


def capture(t):
    data = {}
    c, env = load("QuorumPrice", lambda url: NS(status=200, body=data[url].encode()))
    def get(url):
        with urlopen(Request(url, headers=env["HEADERS"]), timeout=20) as r:
            if r.status != 200:
                raise ValueError(r.status)
            return url, r.read().decode()
    with ThreadPoolExecutor(3) as pool:
        data.update(pool.map(get, env["urls"](t)))
    result = c.record(str(t),"sample")
    print(t,result["closes_cents"],result["verdict"],result["btc_usd_cents"])
    return dict(fetched_utc=datetime.now(timezone.utc).isoformat(),responses=data,local_report=result)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    if out.exists():
        raise FileExistsError(out)
    rows = [capture(int(hour)) for hour in sys.argv[2:]]
    out.write_text(json.dumps(rows, indent=2))
