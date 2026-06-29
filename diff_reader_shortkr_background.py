import csv
import os
import re


READER = "reader_shortkr_header_edit.csv"
BACKGROUND = "background_shortkr_output.csv"
CSV_OUT = "reader_0.003_krjiangegengduan_减背景_差分.csv"
ORIGIN_OUT = "reader_0.003_krjiangegengduan_减背景_差分_Origin导入.txt"


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def parse_cr(header):
    match = re.search(r"Cr=([0-9]+(?:\.[0-9]+)?)", header)
    return float(match.group(1)) if match else None


def fmt_num(value):
    if value is None:
        return ""
    return f"{value:.15g}"


def main():
    reader_rows = read_csv(READER)
    background_rows = read_csv(BACKGROUND)
    reader_header = reader_rows[0]
    background_header = background_rows[0]

    background_by_cr = {}
    for idx, header in enumerate(background_header[1:], start=1):
        cr = parse_cr(header)
        if cr is not None:
            background_by_cr[round(cr, 12)] = idx

    output_header = ["freq"] + [f"{header} - background" for header in reader_header[1:]]
    output_rows = [output_header]

    for reader_row, background_row in zip(reader_rows[1:], background_rows[1:]):
        out = [reader_row[0]]
        for idx, header in enumerate(reader_header[1:], start=1):
            cr = parse_cr(header)
            bg_idx = background_by_cr.get(round(cr, 12) if cr is not None else None)
            reader_value = reader_row[idx] if idx < len(reader_row) else ""
            background_value = (
                background_row[bg_idx]
                if bg_idx is not None and bg_idx < len(background_row)
                else ""
            )
            if reader_value == "" or background_value == "":
                out.append("")
            else:
                out.append(fmt_num(float(reader_value) - float(background_value)))
        output_rows.append(out)

    with open(CSV_OUT, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(output_rows)

    origin_rows = [output_rows[0][:]]
    origin_rows[0] = [
        "Frequency"
        if idx == 0
        else re.sub(r"\s+", " ", value.replace(",", "").strip())
        for idx, value in enumerate(origin_rows[0])
    ]
    origin_rows.extend(output_rows[1:])
    with open(ORIGIN_OUT, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, delimiter="\t", lineterminator="\n").writerows(origin_rows)

    print(f"rows={len(output_rows)} cols={len(output_header)}")
    print(os.path.abspath(CSV_OUT))
    print(os.path.abspath(ORIGIN_OUT))


if __name__ == "__main__":
    main()
