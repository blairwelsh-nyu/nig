"""Herders and farmers: a state-level first look, before any survey microdata.

Question: did herder-related violence rise more in states whose crop mix, fixed before herbicides
spread, was heavier in the crops where herbicide use is concentrated (maize and rice)?

Choices fixed before looking at results:
  - Exposure: maize + rice share of state cropped area, average of 1999-2004 (HarvestStat Africa).
  - Second exposure, for contrast: sorghum + millet share, the dryland cereals of the stubble-grazing zone.
  - Outcome: ACLED events with a Fulani, pastoralist or herder actor, by state and year, 2000-2024.
  - Periods: 2000-09 (base), 2010-13, 2014-17, 2018-21, 2022-24.
  - Comparison outcome: all other ACLED violent events (battles, explosions, violence against civilians, riots).
  - Control: state latitude x period, because herders have moved south for other reasons.

Descriptive only. 37 states; nothing here is causal.

Run:  python -I scripts/01_state_first_look.py
"""
import os

import numpy as np
import pandas as pd
import pyfixest as pf

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = []


def say(*a):
    line = " ".join(str(x) for x in a)
    OUT.append(line)
    print(line)


# ---------------------------------------------------------------- crop mix
h = pd.read_csv(os.path.join(HERE, "data", "raw", "harveststat", "hvstat_africa_data_v1.0.csv"), low_memory=False)
h = h[(h.country == "Nigeria") & h.area.notna()]
base = h[h.harvest_year.between(1999, 2004)].groupby(["admin_1", "product"]).area.mean().unstack(fill_value=0)
tot = base.sum(axis=1)
crop = pd.DataFrame({
    "maize_rice": (base["Maize"] + base["Rice"]) / tot,
    "sorghum_millet": (base["Sorghum"] + base["Millet"]) / tot,
    "area_base": tot,
})
late = h[h.harvest_year.between(2015, 2019)].groupby(["admin_1", "product"]).area.mean().unstack(fill_value=0)
crop["area_growth"] = np.log(late[base.columns.intersection(late.columns)].sum(axis=1) / tot)
crop.index.name = "state"

# ---------------------------------------------------------------- events
a = pd.read_csv(os.path.join(os.path.dirname(HERE), "nigeria_acled.csv"), low_memory=False)
a["state"] = a.admin1.replace({"Nassarawa": "Nasarawa"})
a["d"] = pd.to_datetime(a.event_date)
a["year"] = a.d.dt.year
a = a[a.year.between(2000, 2024)]
actors = a.actor1.fillna("") + "|" + a.actor2.fillna("") + "|" + a.assoc_actor_1.fillna("") + "|" + a.assoc_actor_2.fillna("")
a["herder"] = actors.str.contains("Fulani|Pastoralist|Herder", case=False, regex=True)
viol = a.event_type.isin(["Battles", "Explosions/Remote violence", "Violence against civilians", "Riots"])
lat = a.groupby("state").latitude.mean()

idx = pd.MultiIndex.from_product([sorted(crop.index), range(2000, 2025)], names=["state", "year"])
p = pd.DataFrame(index=idx).reset_index()
p = p.merge(a[a.herder].groupby(["state", "year"]).size().rename("herder").reset_index(), how="left")
p = p.merge(a[viol & ~a.herder].groupby(["state", "year"]).size().rename("other").reset_index(), how="left")
p[["herder", "other"]] = p[["herder", "other"]].fillna(0)
p = p.merge(crop.reset_index(), on="state").merge(lat.rename("lat").reset_index(), on="state")
PER = [("p10_13", 2010, 2013), ("p14_17", 2014, 2017), ("p18_21", 2018, 2021), ("p22_24", 2022, 2024)]
for k, lo, hi in PER:
    p[k] = p.year.between(lo, hi).astype(int)
for v in ["maize_rice", "sorghum_millet", "lat"]:
    p[v + "_z"] = (p[v] - crop[v].mean() if v != "lat" else p[v] - lat.mean()) / (crop[v].std() if v != "lat" else lat.std())
    for k, _, _ in PER:
        p[f"{v}_{k}"] = p[v + "_z"] * p[k]
p.to_csv(os.path.join(HERE, "data", "derived", "state_year_panel.csv"), index=False)

say("HERDERS AND FARMERS: STATE-LEVEL FIRST LOOK (descriptive; 37 states)")
say(f"\nHerder-related events 2000-2024: {int(p.herder.sum()):,}; other violent events: {int(p.other.sum()):,}")
say("Herder-related events by period: " + ", ".join(
    f"{lab} {int(p[p.year.between(lo, hi)].herder.sum())}" for lab, lo, hi in [("2000-09", 2000, 2009)] + [(k[1:].replace('_', '-'), lo, hi) for k, lo, hi in PER]))
say(f"\nMaize + rice share of cropped area, 1999-2004: mean {crop.maize_rice.mean():.2f}, sd {crop.maize_rice.std():.2f}, "
    f"min {crop.maize_rice.min():.2f} ({crop.maize_rice.idxmin()}), max {crop.maize_rice.max():.2f} ({crop.maize_rice.idxmax()})")
say(f"Correlation of maize + rice share with latitude: {np.corrcoef(crop.maize_rice, lat.reindex(crop.index))[0, 1]:+.2f}; "
    f"with sorghum + millet share: {np.corrcoef(crop.maize_rice, crop.sorghum_millet)[0, 1]:+.2f}")

say("\nTop and bottom third of states by maize + rice share: herder-related events per state-year")
crop["third"] = pd.qcut(crop.maize_rice, 3, labels=["low", "middle", "high"])
t = p.merge(crop.third.reset_index(), on="state")
t["per"] = pd.cut(t.year, [1999, 2009, 2013, 2017, 2021, 2024], labels=["2000-09", "2010-13", "2014-17", "2018-21", "2022-24"])
for line in t.groupby(["third", "per"], observed=True).herder.mean().unstack().round(2).to_string().splitlines():
    say("  " + line)
say("  states in the high third: " + ", ".join(crop[crop.third == "high"].index))


def run(dep, expo, with_lat):
    rhs = " + ".join(f"{expo}_{k}" for k, _, _ in PER)
    if with_lat:
        rhs += " + " + " + ".join(f"lat_{k}" for k, _, _ in PER)
    m = pf.fepois(f"{dep} ~ {rhs} | state + year", data=p, vcov={"CRV1": "state"})
    co, se = m.coef(), m.se()
    return "  ".join(f"{k[1:].replace('_', '-')}: {co[f'{expo}_{k}']:+.2f} ({se[f'{expo}_{k}']:.2f})" for k, _, _ in PER)


say("\nPoisson, state and year fixed effects, clustered by state. Coefficient on exposure (per 1 sd) x period,")
say("relative to 2000-09. Standard errors in brackets.")
for expo, lab in [("maize_rice", "Maize + rice share"), ("sorghum_millet", "Sorghum + millet share")]:
    say(f"\n  {lab}")
    say("    herder-related, no control        " + run("herder", expo, False))
    say("    herder-related, latitude x period " + run("herder", expo, True))
    say("    other violence, latitude x period " + run("other", expo, True))

say("\nGrowth in cropped area, 1999-2004 to 2015-19 (log change), against exposure")
say(f"  mean log change {crop.area_growth.mean():+.2f}; correlation with maize + rice share {np.corrcoef(crop.maize_rice, crop.area_growth)[0, 1]:+.2f}")
g = p[p.year.between(2014, 2021)].groupby("state").herder.sum()
say(f"  correlation of area growth with herder-related events 2014-21 (log 1+n): {np.corrcoef(crop.area_growth, np.log1p(g.reindex(crop.index)))[0, 1]:+.2f}")

# ---------------------------------------------------------------- season
a["season"] = a.d.dt.month.map(lambda m: "dry" if m in (12, 1, 2, 3) else ("planting" if m in (4, 5, 6, 7) else "growing_harvest"))
s = a[a.herder].merge(crop.third.reset_index(), on="state")
s["per"] = pd.cut(s.year, [1999, 2013, 2017, 2021, 2024], labels=["2000-13", "2014-17", "2018-21", "2022-24"])
say("\nShare of herder-related events in the dry months after harvest (Dec-Mar; 33% if spread evenly)")
tab = s.groupby(["third", "per"], observed=True).apply(lambda x: f"{(x.season == 'dry').mean():.0%} of {len(x)}", include_groups=False).unstack()
for line in tab.to_string().splitlines():
    say("  " + line)

open(os.path.join(HERE, "output", "state_first_look.txt"), "w").write("\n".join(OUT) + "\n")
