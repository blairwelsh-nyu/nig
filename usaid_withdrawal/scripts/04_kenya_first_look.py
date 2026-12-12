"""Kenya: first look at whether counties that leaned on USAID-run HIV partners
raised their own wage bill more after the January 2025 freeze.

Inputs : data/derived/kenya_partner_by_county_2024.csv, _2025.csv  (script 02)
         data/derived/kenya_county_tests_by_year.csv    (county totals from the same dashboard, 2022-2026;
                                                         2026 runs to about 12 December)
         data/derived/kenya_county_budget_2025_26.csv   (script 03)
         <wiki> : raw wikitext of en.wikipedia.org 'Counties of Kenya' (2019 census population)
Output : data/derived/kenya_county_exposure.csv, output/kenya_first_look.txt
Run    : python3 -I scripts/04_kenya_first_look.py <counties.wiki>

The agency behind each partner is MY classification from partner names and
programme descriptions. Partners with 'USAID' in the name and HJF (the US
military's HIV programme) are certain; the CDC list should be checked against
a PEPFAR planning document before any of this is relied on.
"""
import sys, os, re
import numpy as np, pandas as pd

here = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(here, "..", "data", "derived")
out = os.path.join(here, "..", "output", "kenya_first_look.txt")
L = []
def P(s=""):
    L.append(s); print(s)

def agency(p):
    q = p.upper()
    if q.startswith("HJF"): return "DoD"
    if any(k in q for k in ("USAID", "NURU YA MTOTO", "FAHARI YA JAMII", "STAWISHA PWANI", "AMPATH", "DUMISHA AFYA",
                            "TUJENGE JAMII", "JAMII TEKELEZI", "IMARISHA JAMII", "BORESHA JAMII", "AFYA JIJINI",
                            "APHIA", "LEA TOTO", "EGPAF ZUIA")): return "USAID"
    if any(k in q for k in ("CIHEB", "LVCT", "KCCB", "UMB", "CHS-SHINDA", "COPTIC", "MOH COAG", "MKOMANI", "CHAK",
                            "EGPAF TIMIZA", "EGPAF-TIMIZA", "COUNTY GOVERNMENT", "COUNTY HEALTH", "COUNTY DEPARTMENT",
                            "UCSF", "IRDO", "UON", "HOPE WORLDWIDE", "CHS ")): return "CDC"
    return "none/other"

pt = pd.read_csv(os.path.join(D, "kenya_partner_by_county_2024.csv"))
pt["agency"] = pt["partner"].map(agency)
P("Kenya, 2024: viral-load samples by the agency behind the supporting partner (my classification)")
P(pt.groupby("agency")["samples_received"].sum().sort_values(ascending=False).to_string())
P()
ex = pt.pivot_table(index="county", columns="agency", values="samples_received", aggfunc="sum", fill_value=0)
for a in ("USAID", "CDC", "DoD", "none/other"):
    if a not in ex: ex[a] = 0
ex["samples"] = ex[["USAID", "CDC", "DoD", "none/other"]].sum(axis=1)
ex["usaid_share"] = ex["USAID"] / ex["samples"]

# population, 2019 census
w = open(sys.argv[1], encoding="utf-8").read()
pop = {}
for m in re.finditer(r"\[\[([^\]|]+ County)\|([^\]]+)\]\](.*)", w):
    nums = re.findall(r'align="right" \|([\d,\.]+)', m.group(3))
    if len(nums) >= 3: pop[m.group(2).strip()] = int(nums[2].replace(",", ""))
fix = {"Elgeyo-Marakwet": "Elgeyo Marakwet", "Taita–Taveta": "Taita Taveta", "Taita-Taveta": "Taita Taveta", "Tharaka-Nithi": "Tharaka Nithi",
       "Murang'a": "Muranga", "Nairobi City": "Nairobi", "Nairobi (County)": "Nairobi", "Homa Bay": "Homa Bay"}
pop = {fix.get(k, k): v for k, v in pop.items()}
ex["pop2019"] = ex.index.map(pop)
P(f"population matched for {ex['pop2019'].notna().sum()} of {len(ex)} counties; missing: {list(ex.index[ex['pop2019'].isna()])}")
ex["samples_per_1000"] = 1000 * ex["samples"] / ex["pop2019"]
ex["usaid_per_1000"] = 1000 * ex["USAID"] / ex["pop2019"]
ex["cdc_per_1000"] = 1000 * ex["CDC"] / ex["pop2019"]
ex["lead"] = np.where(ex["samples_per_1000"] < 2, "little US support",
              np.where(ex["usaid_share"] >= 0.6, "USAID", np.where(ex["usaid_share"] <= 0.4, "CDC or DoD", "mixed")))
ex.round(3).to_csv(os.path.join(D, "kenya_county_exposure.csv"))
P()
P("Counties by lead agency (USAID share of samples >= 60% / <= 40%; under 2 samples per 1,000 people = little support)")
for g, x in ex.groupby("lead"):
    P(f"  {g:18s} {len(x):2d}: " + ", ".join(x.index))
P()

b = pd.read_csv(os.path.join(D, "kenya_county_budget_2025_26.csv"))
b["county"] = b["county"].replace({"Murang'a": "Muranga"})
d = ex.join(b.set_index("county"), how="left")
d["comp_growth"] = 100 * (d["comp_employees"] / d["comp_prev_text"] - 1)
d["health_comp_pc"] = d["health_comp_text"] * 1e6 / d["pop2019"]
d["health_comp_share"] = 100 * d["health_comp_text"] / d["comp_employees"]
d["fif_pc"] = d["fif"] * 1e6 / d["pop2019"]
P("Outcome figures from the Controller of Budget's 2025/26 annual report")
P("  wage-bill growth = total county compensation of employees, 2025/26 against 2024/25 (per cent)")
P("  the 2024/25 figure is the one quoted in the 2025/26 report, rounded to Kshs 10 million")
P()
g = d.groupby("lead").agg(n=("samples", "size"), growth_median=("comp_growth", "median"), growth_mean=("comp_growth", "mean"),
                          health_wage_share=("health_comp_share", "median"), health_wage_per_head=("health_comp_pc", "median"),
                          samples_per_1000=("samples_per_1000", "median"))
P(g.round(1).to_string())
P()
ok = d.dropna(subset=["comp_growth", "usaid_per_1000"])
ok2 = ok[(ok["comp_growth"] > -20) & (ok["comp_growth"] < 30)]
for lab, x in (("all counties with both figures", ok), ("dropping growth outside -20..+30% (likely misprints)", ok2)):
    r1 = np.corrcoef(x["usaid_per_1000"], x["comp_growth"])[0, 1]
    r2 = np.corrcoef(x["cdc_per_1000"], x["comp_growth"])[0, 1]
    r3 = np.corrcoef(x["samples_per_1000"], x["comp_growth"])[0, 1]
    P(f"{lab}: n={len(x)}")
    P(f"  correlation of wage-bill growth with USAID-supported patients per 1,000: {r1:+.2f}; with CDC-supported: {r2:+.2f}; with all: {r3:+.2f}")
P()
P("Counties with the largest and smallest wage-bill growth")
P(ok.sort_values("comp_growth")[["lead", "usaid_per_1000", "cdc_per_1000", "comp_prev_text", "comp_employees", "comp_growth"]].round(1).to_string())

# --- did testing fall more where USAID led? (the comparison everything else rests on)
t = pd.read_csv(os.path.join(D, "kenya_county_tests_by_year.csv"))
w = t.pivot(index="county", columns="year", values="samples_received")
dd = ex.join(w)
g = dd.groupby("lead")[[2022, 2023, 2024, 2025, 2026]].sum()
for y in (2023, 2025, 2026): g[f"{y} as share of 2024"] = g[y] / g[2024]
P()
P("Viral-load samples received at laboratories, by county group (2026 is to about 12 December)")
P(g.round(2).to_string())
for y in (2023, 2025, 2026): dd[f"r{y}"] = dd[y] / dd[2024]
m = dd[dd["lead"].isin(["USAID", "CDC or DoD"])].groupby("lead")[["r2023", "r2025", "r2026"]].median()
P()
P("Median county, year as share of 2024")
P(m.round(2).to_string())
f25 = os.path.join(D, "kenya_partner_by_county_2025.csv")
if os.path.exists(f25):
    p25 = pd.read_csv(f25); p25["agency"] = p25["partner"].map(agency)
    a = pd.DataFrame({"2024": pt.groupby("agency")["samples_received"].sum(), "2025": p25.groupby("agency")["samples_received"].sum()})
    a["2025 as share of 2024"] = a["2025"] / a["2024"]
    P()
    P("Samples by the agency behind the partner, 2024 and 2025")
    P(a.round(2).to_string())
open(out, "w").write("\n".join(L) + "\n")
