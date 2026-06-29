import argparse
import csv
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict


NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def col_to_idx(cell_ref):
    letters = re.match(r"([A-Z]+)", cell_ref).group(1)
    idx = 0
    for ch in letters:
        idx = idx * 26 + ord(ch) - 64
    return idx - 1


def read_shared_strings(zf):
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    return ["".join((t.text or "") for t in si.iter(NS + "t")) for si in root.findall(NS + "si")]


def cell_value(cell, shared_strings):
    v = cell.find(NS + "v")
    typ = cell.attrib.get("t")
    if typ == "s" and v is not None:
        return shared_strings[int(v.text)]
    if typ == "inlineStr":
        return "".join((t.text or "") for t in cell.iter(NS + "t"))
    return v.text if v is not None else None


def read_sheet_rows(path):
    with zipfile.ZipFile(path) as zf:
        shared_strings = read_shared_strings(zf)
        sheet = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        for row in sheet.find(NS + "sheetData").findall(NS + "row"):
            values = []
            for cell in row.findall(NS + "c"):
                idx = col_to_idx(cell.attrib["r"])
                while len(values) < idx:
                    values.append(None)
                values.append(cell_value(cell, shared_strings))
            yield values


def fmt_num(value):
    if value is None:
        return ""
    return f"{value:.15g}"


def normalize_freq(value):
    rounded = round(value)
    if abs(value - rounded) < 1e-3:
        return float(rounded)
    return round(value, 9)


def parse_row(row, layout):
    if layout == "cr_ks_freq_db":
        cr = float(row[0])
        ks = float(row[1])
        return (round(cr, 12), ks), float(row[2]), float(row[3])
    if layout == "ks_kc_freq_db":
        ks = float(row[0])
        kc = float(row[1])
        cr = (1 + kc) * 10
        return (round(cr, 12), ks), float(row[2]), float(row[3])
    if layout == "ks_kc_freq_db_cr10_cs":
        ks = float(row[0])
        kc = float(row[1])
        cr = 10.0
        cs = (1 + kc) * 10
        return (round(cr, 12), round(cs, 12), ks), float(row[2]), float(row[3])
    if layout == "kr_ks_kc_freq_db":
        kr = float(row[0])
        ks = float(row[1])
        kc = float(row[2])
        cr = (1 + kr) * 10
        cs = (1 + kc) * 10
        return (round(cr, 12), round(cs, 12), ks), float(row[3]), float(row[4])
    if layout == "kr_freq_db":
        kr = float(row[0])
        cr = (1 + kr) * 10
        return (round(cr, 12),), float(row[1]), float(row[2])
    raise ValueError(f"Unknown layout: {layout}")


def header_for(keys, layout):
    if layout == "kr_ks_kc_freq_db":
        return ["freq"] + [f"Cr={cr:g}, Cs={cs:g}, ks={ks:.3f} dB" for cr, cs, ks in keys]
    if layout == "ks_kc_freq_db_cr10_cs":
        return ["freq"] + [f"Cr={cr:g}, Cs={cs:g}, ks={ks:.3f} dB" for cr, cs, ks in keys]
    if layout == "kr_freq_db":
        return ["freq"] + [f"Cr={cr:g} dB" for (cr,) in keys]
    return ["freq"] + [f"Cr={cr:g}, ks={ks:.3f} dB" for cr, ks in keys]


def min_cols(layout):
    return {
        "cr_ks_freq_db": 4,
        "ks_kc_freq_db": 4,
        "kr_ks_kc_freq_db": 5,
        "kr_freq_db": 3,
        "ks_kc_freq_db_cr10_cs": 4,
    }[layout]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument(
        "--layout",
        choices=[
            "cr_ks_freq_db",
            "ks_kc_freq_db",
            "kr_ks_kc_freq_db",
            "kr_freq_db",
            "ks_kc_freq_db_cr10_cs",
        ],
        required=True,
    )
    args = parser.parse_args()

    rows = read_sheet_rows(args.source)
    source_header = next(rows)
    data = defaultdict(dict)
    all_freqs = set()
    required_cols = min_cols(args.layout)

    for row in rows:
        if len(row) < required_cols or not row[0]:
            continue
        key, freq, db = parse_row(row, args.layout)
        freq = normalize_freq(freq)
        data[key][freq] = db
        all_freqs.add(freq)

    keys = sorted(data)
    freqs = sorted(all_freqs)
    with open(args.output, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(header_for(keys, args.layout))
        for freq in freqs:
            writer.writerow([fmt_num(freq)] + [fmt_num(data[key].get(freq)) for key in keys])

    print(f"source_header={source_header}")
    print(f"series={len(keys)} freq_points={len(freqs)} rows={len(freqs) + 1} cols={len(keys) + 1}")
    print(os.path.abspath(args.output))


if __name__ == "__main__":
    main()
