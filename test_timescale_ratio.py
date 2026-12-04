import csv
from math import exp
from pathlib import Path
import unittest

try:
    from timescale_ratio import paired
except ModuleNotFoundError as exc:
    if exc.name not in ("numpy","scipy"):
        raise
    paired=None

OUT=Path(__file__).parent/"outputs/timescale_ratio"


def rows(name):
    with (OUT/name).open() as stream:
        return list(csv.DictReader(stream))


class RatioChecks(unittest.TestCase):
    @unittest.skipUnless(paired,"requires NumPy and SciPy")
    def test_first_free_update(self):
        series,kind,start,period=paired(lambda s:(1,), (1,),(-1,),[(1,)],5)
        self.assertEqual((series,kind,start,period),([((1,),(-1,)),((1,),(1,))],"rejoined",1,1))

    @unittest.skipUnless(paired,"requires NumPy and SciPy")
    def test_shift_and_limit(self):
        flip=lambda s:(-s[0],)
        for limit,kind in [(1,"unresolved"),(2,"phase_shift")]:
            self.assertEqual(paired(flip,(1,),(-1,),[(1,),(-1,)],limit)[1],kind)

    def test_sampling_after_nd_updates(self):
        trace={(r["k"],r["eps"],r["n"]):float(r["A"]) for r in rows("closure_trace.csv")}
        for r in rows("closure.csv"):
            self.assertEqual(float(r["A"]),trace[r["k"],r["eps"],r["Nd"]])

    def test_observed_brackets(self):
        scan={(r["Nd"],r["eps"],r["delta"]):float(r["R"]) for r in rows("spinodal.csv")}
        for r in rows("crossings.csv"):
            self.assertGreater(scan[r["Nd"],r["eps"],r["lo"]],exp(-1))
            self.assertLess(scan[r["Nd"],r["eps"],r["hi"]],exp(-1))

    def test_response_denominator(self):
        data=rows("binary.csv")
        for r in rows("response_rates.csv"):
            group=[x for x in data if x["eps"]==r["eps"]]
            seeds={x["seed"] for x in group}
            responding={x["seed"] for x in group if int(x["ham0"])}
            self.assertEqual(len(seeds),64)
            self.assertEqual(len(responding)/len(seeds),float(r["response_fraction"]))
