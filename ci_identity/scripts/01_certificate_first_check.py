"""
Cote d'Ivoire, legal identity after the 2002-2011 partition: first check.

Question: in 2018-19, do children born in the former rebel-held zone during the partition still hold
birth certificates at a lower rate than children born at the same time in the government-held zone,
over and above the gap for children born after reunification?

Input (NOT in this repo; download from the World Bank Microdata Library, catalogue 4292, free account):
  EHCVM 2018-2019 Cote d'Ivoire, Stata files s00_me_civ2018, s01_me_civ2018, ehcvm_individu_civ2018.
  The birth-certificate question (s01q05) is asked of household members aged 0-14 only.

Zone coding is by departement of current residence and is my own rough coding from maps of the
2002-2011 ceasefire line; departements the line or buffer zone crossed are dropped. It needs replacing
with a digitised line before any real use.

Run:  python -I scripts/01_certificate_first_check.py PATH_TO_UNZIPPED_EHCVM_FOLDER
Writes output/certificate_first_check.txt and output/certificate_by_birth_year.png
"""
import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyfixest as pf

warnings.filterwarnings("ignore")
D = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
os.makedirs(OUT, exist_ok=True)

REBEL = """KORHOGO DIKODOUGOU SINEMATIALI M'BENGUE BOUNDIALI KOUTO TENGRELA FERKESSEDOUGOU OUANGOLODOUGOU KONG
ODIENNE MADINANI SAMATIGUILA SEGUELON MINIGNAN KANIASSO TOUBA KORO OUANINOU SEGUELA KANI MANKONO DIANRA BOUAKE
BEOUMI BOTRO KATIOLA DABAKALA NIAKARAMADOUGOU MAN DANANE BIANKOUMA ZOUAN-HOUNIEN SIPILOU BOUNA DOROPO TEHINI
VAVOUA FACOBLY CODE100""".split()   # CODE100: unlabelled departement code 100, in Kabadougou region
ON_LINE = "BANGOLO KOUIBLY ZUENOULA TIEBISSOU DIDIEVI M'BAHIAKRO PRIKRO NASSIAN SANDEGUE SAKASSOU KOUNAHIRI DUEKOUE".split()

rd = pd.io.stata.StataReader(os.path.join(D, "s00_me_civ2018.dta"))
h = rd.read(convert_categoricals=False)
dep = rd.value_labels()["s00q02"]
s = pd.read_stata(os.path.join(D, "s01_me_civ2018.dta"), convert_categoricals=False)
i = pd.read_stata(os.path.join(D, "ehcvm_individu_civ2018.dta"), convert_categoricals=False)
m = (s.merge(i[["grappe", "menage", "numind", "age", "hhweight", "scol", "ea", "sexe"]],
             left_on=["grappe", "menage", "s01q00a"], right_on=["grappe", "menage", "numind"])
      .merge(h[["grappe", "menage", "s00q02", "s00q04"]], on=["grappe", "menage"]))
m["dep"] = m.s00q02.map(dep).fillna("CODE100")
m["zone"] = np.where(m.dep.isin(REBEL), "rebel", np.where(m.dep.isin(ON_LINE), "line", "gov"))
m["by"] = m.s01q03c.fillna(m.ea - m.age)
m["hh"] = m.grappe * 1000 + m.menage

k = m[m.s01q05.isin([1, 2]) & m.by.between(2004, 2018) & (m.zone != "line")].copy()
k["cert"] = (k.s01q05 == 1) * 100.0
k["shown"] = (k.s01q06 == 1) * 100.0
k["fn"] = (k.zone == "rebel") * 1
k["war"] = (k.by <= 2010) * 1
k["fnwar"] = k.fn * k.war
L = []
P = lambda *a: L.append(" ".join(str(x) for x in a))

P("EHCVM 2018-19, children aged 0-14 asked the birth-certificate question:", int(m.s01q05.isin([1, 2]).sum()))
P("Kept (born 2004-2018, departements on the line dropped):", len(k),
  "| rebel zone", int(k.fn.sum()), "| government zone", int((1 - k.fn).sum()))
P("Departements: rebel", k[k.fn == 1].dep.nunique(), "| government", k[k.fn == 0].dep.nunique(),
  "| dropped as on the line", len(ON_LINE))
P("")
P("A. Share holding a birth certificate (%), survey-weighted, by year of birth")
t = k.groupby(["by", "zone"]).apply(lambda g: pd.Series(
    {"cert": np.average(g.cert, weights=g.hhweight), "n": len(g)})).unstack()
t.columns = ["cert_gov", "cert_rebel", "n_gov", "n_rebel"]
t["gap"] = t.cert_rebel - t.cert_gov
P(t.round(1).to_string())
P("")
P("B. Difference-in-differences: rebel zone x born 2004-2010, relative to born 2012-2018 (2011 dropped).")
P("   Departement and birth-year fixed effects, weights, standard errors clustered by departement.")
kk = k[k.by != 2011]


def run(d, lab, y="cert"):
    f = pf.feols(f"{y} ~ fnwar | dep + by", data=d, weights="hhweight", vcov={"CRV1": "dep"})
    g = pf.feols(f"{y} ~ fn | by", data=d[d.war == 0], weights="hhweight", vcov={"CRV1": "dep"})
    P(f"   {lab:36s} DiD {f.coef()['fnwar']:6.1f} (SE {f.se()['fnwar']:.1f})  n={len(d):6d}"
      f" | gap among born 2012-18: {g.coef()['fn']:6.1f} (SE {g.se()['fn']:.1f})")
    return f


f0 = run(kk, "all")
run(kk[kk.dep != "ABIDJAN"], "excluding Abidjan")
run(kk[kk.s01q15 == 3], "Ivorian nationals")
run(kk[(kk.s01q15 == 3) & (kk.s01q17 == 1) & (kk.s01q18 == 2)], "nationals who never lived elsewhere")
run(kk[kk.s00q04 == 2], "rural")
run(kk[kk.s00q04 == 1], "urban")
P("   Outcome: certificate shown to the interviewer")
run(kk, "all", "shown")
ci = f0.confint().loc["fnwar"]
P(f"   95% interval for the main estimate: {ci.iloc[0]:.1f} to {ci.iloc[1]:.1f} points")
P("")
P("C. Descriptive only (not causal): school attendance in 2017/18 and holding a certificate, ages 6-14")
c = m[m.s01q05.isin([1, 2]) & m.age.between(6, 14)].copy()
c["cert"] = (c.s01q05 == 1) * 1
c["insch"] = c.scol * 100.0
P(f"   attending: with certificate {np.average(c.insch[c.cert==1], weights=c.hhweight[c.cert==1]):.1f}%"
  f" | without {np.average(c.insch[c.cert==0], weights=c.hhweight[c.cert==0]):.1f}%  (n={len(c)})")
for fe, lab in [("dep + age + sexe", "departement, age, sex fixed effects"),
                ("hh + age + sexe", "household (sibling), age, sex fixed effects")]:
    f = pf.feols(f"insch ~ cert | {fe}", data=c, vcov={"CRV1": "dep"})
    P(f"   difference with {lab}: {f.coef()['cert']:.1f} (SE {f.se()['cert']:.1f})")
open(os.path.join(OUT, "certificate_first_check.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))

fig, ax = plt.subplots(figsize=(8, 4.6), dpi=200)
ax.axvspan(2003.5, 2010.5, color="#f1f3f5", zorder=0)
ax.plot(t.index, t.cert_gov, color="#6b7280", lw=2, marker="o", ms=4)
ax.plot(t.index, t.cert_rebel, color="#257de0", lw=2, marker="o", ms=4)
ax.text(2018.2, t.cert_gov.iloc[-1], "Government-held\nzone", color="#6b7280", va="center", fontsize=9)
ax.text(2018.2, t.cert_rebel.iloc[-1] - 5, "Former rebel-held\nzone", color="#257de0", va="center", fontsize=9)
ax.text(2007, 97, "Born during the partition", ha="center", fontsize=9, color="#4b5563")
ax.set_xlim(2003.5, 2021.2)
ax.set_ylim(30, 100)
ax.set_xticks(range(2004, 2019, 2))
ax.set_ylabel("Children holding a birth certificate in 2018-19 (%)")
ax.set_xlabel("Year of birth")
ax.set_title("No extra gap for children born in the rebel zone during the partition", loc="left", fontsize=11)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.grid(axis="y", color="#e5e7eb", lw=0.6)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "certificate_by_birth_year.png"))
