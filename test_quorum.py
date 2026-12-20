import unittest
import json
from pathlib import Path
from types import SimpleNamespace as NS


def load(name, fetch):
    identity = lambda f: f
    gl = NS(public=NS(write=identity, view=identity), contract=NS(Contract=object),
            message=NS(sender_address="A"), vm=NS(UserError=ValueError),
            nondet=NS(web=NS(get=lambda url, **kw: fetch(url))), eq_principle=NS(strict_eq=lambda f: f()))
    env = dict(gl=gl, TreeMap=dict)
    src = Path(__file__).with_name(name+".py").read_text()
    compile(src, name, "exec")
    exec(src.replace("import genlayer as gl","").replace("from genlayer.storage import TreeMap",""),env)
    c = env[name]()
    for field in env[name].__annotations__:
        setattr(c,field,{})
    return c,env


def response(d):
    return NS(status=200,body=json.dumps(d).encode())


class QuorumTests(unittest.TestCase):
    def setUp(self):
        self.t = 1704067200
        self.rows = [[[self.t,99,101,100,100,5]],{"data":{"pair":"BTC/USD","ohlc":[{"low":"99","high":"101","timestamp":str(self.t),"close":"100.20"}]}},
                     [[self.t*1000,1,100.1,101,99,5]]]
        self.c,self.env = load("QuorumPrice",lambda url: response(self.rows[self.env["urls"](self.t).index(url)]))
        self.agg = self.env["aggregate"]

    def test_three_formats(self):
        r = self.c.record(str(self.t),"run")
        self.assertEqual(r["closes_cents"],[10000,10020,10010])
        self.assertEqual(self.c.get_report("a-run")["btc_usd_cents"],10010)
        with self.assertRaises(ValueError):
            self.c.record(str(self.t),"run")

    def test_wrong_hour_and_duplicate(self):
        self.rows[0] *= 2
        self.rows[2][0][0] += 1
        self.assertEqual(self.c.record(str(self.t),"x")["verdict"],"INSUFFICIENT")

    def test_spread(self):
        self.assertEqual(self.agg([10000,None,10050]),("PAIR",10025))
        self.assertEqual(self.agg([10000,10051,None]),("DIVERGENT",None))
        self.assertEqual(self.agg([10000,10040,10080]),("AMBIGUOUS",None))
        self.assertEqual(self.agg([99999,10001,10000]),("PAIR",10000))

    def test_bad_cents(self):
        for value in ["0","-1","1.001","NaN",True,"1e5"]:
            with self.assertRaises(ValueError):
                self.env["cents"](value)

    def test_time(self):
        for t in ["9999998400","1704067201"]:
            with self.assertRaises(ValueError):
                self.c.record(t,"x")


from itertools import combinations_with_replacement, permutations
import unittest


class PriceSafety(unittest.TestCase):
    def setUp(self):
        self.c, self.env = load("QuorumPrice", lambda url: response([]))

    def test_permutation_invariance(self):
        agg = self.env["aggregate"]
        for triple in combinations_with_replacement([None,9900,9999,10000,10050,10051,10100],3):
            outcomes = {agg(p) for p in permutations(triple)}
            self.assertEqual(len(outcomes),1)
            status,price = outcomes.pop()
            valid = [x for x in triple if x is not None]
            if price is not None:
                self.assertGreaterEqual(len(valid),2)
                self.assertTrue(min(valid)<=price<=max(valid))
                self.assertIn(status,["PAIR","FULL"])
            else:
                self.assertIn(status,["INSUFFICIENT","DIVERGENT","AMBIGUOUS"])

    def test_outage(self):
        def fail(url, **kw):
            raise TimeoutError()
        self.env["gl"].nondet.web.get = fail
        r = self.c.record("1704067200","timeout")
        self.assertEqual(r["closes_cents"],[None]*3)
        self.assertIsNone(r["btc_usd_cents"])

    def test_consensus_abort_no_write(self):
        def abort(fn):
            fn()
            raise RuntimeError("simulated disagreement")
        self.env["gl"].eq_principle.strict_eq = abort
        with self.assertRaises(RuntimeError):
            self.c.record("1704067200","x")
        self.assertEqual(self.c.reports,{})

    def test_isolated_keys(self):
        self.c.record("1704067200","x")
        self.env["gl"].message.sender_address="B"
        self.c.record("1704067200","x")
        self.assertEqual(set(self.c.reports),{"a-x","b-x"})
        self.assertEqual(self.c.get_report("c-x"),{})

    def test_http_error_ignored(self):
        def fail(url, **kw):
            r=response([[1704067200,1,2,3,100,5]])
            r.status=429
            return r
        self.env["gl"].nondet.web.get = fail
        self.assertEqual(self.c.record("1704067200","x")["verdict"],"INSUFFICIENT")

class LiveReplay(unittest.TestCase):
    def test_archived_hours(self):
        samples = json.loads(Path(__file__).with_name("samples.json").read_text())
        self.assertEqual(len(samples), 3)
        for row, median in zip(samples,[4247000,9421100,8766200]):
            c,env=load("QuorumPrice", lambda url: NS(status=200,body=row["responses"][url].encode()))
            r=c.record(row["local_report"]["hour"],"sample")
            self.assertEqual(r,row["local_report"])
            self.assertEqual(r["btc_usd_cents"],median)
            self.assertEqual(len(r["used"]),3)

    def test_wrong_pair(self):
        c,env=load("QuorumPrice",lambda url:response([]))
        with self.assertRaises(ValueError):
            env["price"](1,{"data":{"pair":"BTC/EUR","ohlc":[dict(timestamp="1",low="1",close="2",high="3")]}},1)

    def test_outside_range(self):
        c,env=load("QuorumPrice",lambda url:response([]))
        with self.assertRaises(ValueError):
            env["price"](0,[[1,90,100,95,101,1]],1)

    def test_excluded_source(self):
        row=json.loads(Path(__file__).with_name("samples.json").read_text())[0]
        data=row["responses"]
        url=row["local_report"]["sources"][2]
        data[url]="[[1704067200000,50000,50000,51000,49000,1]]"
        c,env=load("QuorumPrice",lambda url:NS(status=200,body=data[url].encode()))
        self.assertEqual(c.record("1704067200","test")["used"],["coinbase","bitstamp"])
