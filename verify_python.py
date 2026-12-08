"""Mirror of testComputeShipwreck.m + comparison with the exported MATLAB CSV (tes01.csv)."""
import csv, itertools, copy, numpy as np
from shipwreck_model import *

def close(a, b, rt=1e-12): np.testing.assert_allclose(a, b, rtol=rt, atol=0)
def raises(ident, s):
    try: compute_shipwreck(s)
    except ShipwreckError as e:
        assert e.ident == ident, (e.ident, ident); return
    raise AssertionError("no error " + ident)

ok = []
def T(name, f): f(); ok.append(name); print("PASS", name)

def t_centered():
    s = default_scenario(); r = compute_shipwreck(s)
    close(r["values"][:, 1], [3e6/(.015*20*.85), 3e6/(.015*20), 3e6/.015, 3e6, 1.2e6, 7.2e5, 3.6e5, 2.88e5])
    close(r["values"][0, 0], 3e6/np.prod(s["parameters"][0:3, 2]))
    close(r["values"][0, 2], 3e6/np.prod(s["parameters"][0:3, 0]))
def t_inverse():
    s = default_scenario(); s["mode"] = "inverse"; s["anchor"] = [94000]*3; r = compute_shipwreck(s)
    close(r["values"][3, 1], 94000/(.4*.6*.5*.8))
    close(r["values"][0, 0], 94000/np.prod(s["parameters"][:, 2]))
    close(r["values"][0, 2], 94000/np.prod(s["parameters"][:, 0]))
def t_forward_zero():
    s = default_scenario(); s["mode"] = "forward"; s["anchor"] = [100, 200, 300]; s["parameters"][0, :] = 0
    r = compute_shipwreck(s); assert np.all(r["values"][1:] == 0)
    s["mode"] = "centered"; raises("Shipwreck:ZeroDivision", s)
def t_invalid():
    s = default_scenario(); s["parameters"][0, 2] = 1.1; raises("Shipwreck:Probability", s)
    s = default_scenario(); s["anchor"] = [3, 2, 4]; raises("Shipwreck:Order", s)
def t_schema():
    s = default_scenario(); compute_shipwreck(s); s["schemaVersion"] = 2; raises("Shipwreck:Schema", s)
def t_corners():
    for mode in ["forward", "centered", "inverse"]:
        s = default_scenario(); s["mode"] = mode; s["anchor"] = [100, 200, 300]
        r = compute_shipwreck(s); samples = []
        for k in range(128):
            q = copy.deepcopy(s)
            for i in range(7):
                v = s["parameters"][i, 2 * ((k >> i) & 1)]; q["parameters"][i, :] = v
            for a in range(2):
                q["anchor"] = [s["anchor"][2 * a]] * 3
                samples.append(compute_shipwreck(q)["values"][:, 1])
        S = np.array(samples).T
        close(r["values"][:, 0], S.min(1)); close(r["values"][:, 2], S.max(1))
def t_roundtrip():
    s = default_scenario(); s["parameters"] = np.tile(s["parameters"][:, [1]], (1, 3))
    s["mode"] = "forward"; s["anchor"] = [1000]*3; r = compute_shipwreck(s)
    s["mode"] = "inverse"; s["anchor"] = list(r["values"][7, :]); z = compute_shipwreck(s)
    close(z["values"], r["values"])
# Values exported by the MATLAB app (tes01.csv, centered default scenario): Low, Nominal, High per stage B..K
MATLAB_CSV = [[7735485.08743516,11764705.8823529,19156858.7540858],[7561436.67296787,10000000,13840830.449827],
 [173913043.478261,200000000,235294117.647059],[3000000,3000000,3000000],[1020000,1200000,1380000],
 [520200,720000,952200],[221085,360000,547515],[150337.8,288000,503713.8]]
def t_csv():
    r = compute_shipwreck(default_scenario())["values"]; ref = np.array(MATLAB_CSV)
    close(r, ref, 1e-13)
    print("   max rel diff vs MATLAB CSV export:", np.max(np.abs(r-ref)/ref))
def t_readme():
    r = compute_shipwreck(default_scenario())["values"][:, 1]
    close(r, [11764705.882352941, 1e7, 2e8, 3e6, 1.2e6, 7.2e5, 3.6e5, 2.88e5])
    s = default_scenario(); s["mode"] = "inverse"; s["anchor"] = [94000]*3
    close(compute_shipwreck(s)["values"][3, 1], 979166.6666666666)

for n, f in [("centered", t_centered), ("inverse", t_inverse), ("forwardZero", t_forward_zero),
             ("invalid", t_invalid), ("schema", t_schema), ("allCorners(3 modes x 256)", t_corners),
             ("roundTrip", t_roundtrip), ("matches MATLAB tes01.csv", t_csv), ("README nominal values", t_readme)]:
    T(n, f)
print(f"\n{len(ok)}/9 passed")
