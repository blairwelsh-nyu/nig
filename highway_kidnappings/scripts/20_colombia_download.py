"""
Colombia: download open toll-traffic and crime data (datos.gov.co, Socrata) and municipality boundaries (HDX).

Free public downloads, no key, no quota. Files are saved as published.

  ani_trafico.csv          ANI 'Tráfico Vehicular ANI' (8yi9-t44c): vehicles per toll station, tariff category and MONTH, 2014-
  peajes_invias.csv        INVÍAS 'Peajes' (68qj-5xux): toll stations on the national network with coordinates
  secuestro.csv            MinDefensa kidnappings, by day and municipality, 2003-
  pirateria_terrestre.csv  MinDefensa highway robbery of cargo/passenger vehicles, by day, municipality and rural/urban
  terrorismo.csv           MinDefensa terrorism acts, by day, municipality and rural/urban
  voladura_vias.csv        MinDefensa bombing of bridges and roads, by day and municipality
  masacres.csv             MinDefensa massacres
  municipios/              HDX COD-AB Colombia administrative boundaries (admin 2 = municipality), not committed

Run from highway_kidnappings/:  python -I scripts/20_colombia_download.py
"""
import os
import zipfile

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(os.path.dirname(HERE), "data", "raw", "colombia")
CA = os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE") or (
    "/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else True)
SETS = {"ani_trafico": "8yi9-t44c", "peajes_invias": "68qj-5xux", "secuestro": "d7zw-hpf4",
        "pirateria_terrestre": "sutf-7dyz", "terrorismo": "yi5j-5fe9", "voladura_vias": "m98b-cdys",
        "masacres": "u8eq-92tb"}
ADMIN = ("https://data.humdata.org/dataset/50ea7fee-f9af-45a7-8a52-abb9c790a0b6/resource/"
         "32fba556-0109-4d1c-84cb-c8abddf7775b/download/col-administrative-divisions-shapefiles.zip")


def main():
    os.makedirs(RAW, exist_ok=True)
    lines = []
    for name, sid in SETS.items():
        url = f"https://www.datos.gov.co/api/views/{sid}/rows.csv?accessType=DOWNLOAD"
        r = requests.get(url, timeout=600, verify=CA)
        r.raise_for_status()
        with open(os.path.join(RAW, name + ".csv"), "wb") as f:
            f.write(r.content)
        n = r.content.count(b"\n") - 1
        lines.append(f"{name}.csv  https://www.datos.gov.co/d/{sid}  rows={n}")
        print(lines[-1], flush=True)
    mdir = os.path.join(RAW, "municipios")
    os.makedirs(mdir, exist_ok=True)
    zp = os.path.join(mdir, "col_admin.zip")
    if not os.path.exists(zp):
        with requests.get(ADMIN, stream=True, timeout=900, verify=CA) as q, open(zp, "wb") as f:
            q.raise_for_status()
            for chunk in q.iter_content(1 << 20):
                f.write(chunk)
    names = zipfile.ZipFile(zp).namelist()
    print("admin zip:", [n for n in names if n.lower().endswith(".shp")])
    with open(os.path.join(RAW, "SOURCE.txt"), "w") as f:
        f.write("Colombia open data, downloaded unchanged from datos.gov.co (Socrata CSV export).\n"
                + "\n".join(lines) + "\nmunicipios/: HDX COD-AB Colombia (CC BY-IGO), " + ADMIN + "\n")


if __name__ == "__main__":
    main()
