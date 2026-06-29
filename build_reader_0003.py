import csv
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict


NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
SOURCE = "reader_0003_source.xlsx"
CSV_OUT = "reader_0.003_分列.csv"
ORIGIN_OUT = "reader_0.003_分列_Origin导入.txt"
CS_VALUES = [8.0, 10.0, 12.0]
KS = 0.003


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


def main():
    rows = read_rows(SOURCE)
    next(rows)
    data = defaultdict(dict)
    all_freqs = set()

    for row in rows:
        for group_idx, cs in enumerate(CS_VALUES):
            base = group_idx * 3
            if len(row) <= base + 2 or not row[base]:
                continue
            kr = float(row[base])
            freq = normalize_freq(float(row[base + 1]))
            db = float(row[base + 2])
            cr = round((1 + kr) * 10, 12)
            key = (cr, cs, KS)
            data[key][freq] = db
            all_freqs.add(freq)

    keys = sorted(data, key=lambda item: (item[1], item[0], item[2]))
    freqs = sorted(all_freqs)
    header = ["freq"] + [f"Cr={cr:g}, Cs={cs:g}, ks={ks:.3f} dB" for cr, cs, ks in keys]
    output_rows = [header]
    for freq in freqs:
        output_rows.append([fmt_num(freq)] + [fmt_num(data[key].get(freq)) for key in keys])

    with open(CSV_OUT, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(output_rows)

    origin_rows = [output_rows[0][:]]
    origin_rows[0] = [
        "Frequency" if i == 0 else re.sub(r"\s+", " ", value.replace(",", "").strip())
        for i, value in enumerate(origin_rows[0])
    ]
    origin_rows.extend(output_rows[1:])
    with open(ORIGIN_OUT, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, delimiter="\t", lineterminator="\n").writerows(origin_rows)

    print(f"series={len(keys)} freq_points={len(freqs)} rows={len(output_rows)} cols={len(header)}")
    print(os.path.abspath(CSV_OUT))
    print(os.path.abspath(ORIGIN_OUT))


if __name__ == "__main__":
    main()
