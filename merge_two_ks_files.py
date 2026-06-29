import csv
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict


NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
SOURCES = [
    ("merge_ks001_source.xlsx", 0.01),
    ("merge_ks01_source.xlsx", 0.1),
]
CSV_OUT = "kr-0.4_kc-0.2_ks合并_分列.csv"
ORIGIN_OUT = "kr-0.4_kc-0.2_ks合并_分列_Origin导入.txt"


def col_to_idx(cell_ref):
    idx = 0
    for ch in re.match(r"([A-Z]+)", cell_ref).group(1):
        idx = idx * 26 + ord(ch) - 64
    return idx - 1


def shared_strings(zf):
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    return ["".join((t.text or "") for t in si.iter(NS + "t")) for si in root.findall(NS + "si")]


def cell_value(cell, strings):
    v = cell.find(NS + "v")
    typ = cell.attrib.get("t")
    if typ == "s" and v is not None:
        return strings[int(v.text)]
    if typ == "inlineStr":
        return "".join((t.text or "") for t in cell.iter(NS + "t"))
    return v.text if v is not None else None


def read_rows(path):
    with zipfile.ZipFile(path) as zf:
        strings = shared_strings(zf)
        sheet = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        for row in sheet.find(NS + "sheetData").findall(NS + "row"):
            values = []
            for cell in row.findall(NS + "c"):
                idx = col_to_idx(cell.attrib["r"])
                while len(values) < idx:
                    values.append(None)
                values.append(cell_value(cell, strings))
            yield values


def normalize_freq(value):
    rounded = round(value)
    if abs(value - rounded) < 1e-3:
        return float(rounded)
    return round(value, 9)


def fmt_num(value):
    if value is None:
        return ""
    return f"{value:.15g}"


def origin_header(text, index):
    if index == 0:
        return "Frequency"
    text = text.replace(",", "")
    text = re.sub(r"\s+", " ", text.strip())
    return text


def main():
    data = defaultdict(dict)
    all_freqs = set()

    for path, ks in SOURCES:
        rows = read_rows(path)
        next(rows)
        for row in rows:
            if len(row) < 4 or not row[0]:
                continue
            kr = float(row[0])
            kc = float(row[1])
            freq = normalize_freq(float(row[2]))
            db = float(row[3])
            cr = round((1 + kr) * 10, 12)
            cs = round((1 + kc) * 10, 12)
            key = (cr, cs, ks)
            data[key][freq] = db
            all_freqs.add(freq)

    keys = sorted(data)
    freqs = sorted(all_freqs)
    header = ["freq"] + [f"Cr={cr:g}, Cs={cs:g}, ks={ks:.3f} dB" for cr, cs, ks in keys]

    rows = [header]
    for freq in freqs:
        rows.append([fmt_num(freq)] + [fmt_num(data[key].get(freq)) for key in keys])

    with open(CSV_OUT, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)

    origin_rows = [rows[0][:]]
    origin_rows[0] = [origin_header(value, i) for i, value in enumerate(origin_rows[0])]
    origin_rows.extend(rows[1:])
    with open(ORIGIN_OUT, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, delimiter="\t", lineterminator="\n").writerows(origin_rows)

    print(f"series={len(keys)} freq_points={len(freqs)} rows={len(rows)} cols={len(header)}")
    print(os.path.abspath(CSV_OUT))
    print(os.path.abspath(ORIGIN_OUT))


if __name__ == "__main__":
    main()
