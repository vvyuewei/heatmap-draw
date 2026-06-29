import csv
import os
import re


DETECT = "bg_detect_separated.csv"
BACKGROUND = "background_separated.csv"
OUTPUT = "bg_detect_minus_background.csv"


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def parse_cr(header):
    match = re.search(r"Cr=([0-9]+(?:\.[0-9]+)?)", header)
    if not match:
        return None
    return float(match.group(1))


def fmt_num(value):
    if value is None:
        return ""
    return f"{value:.15g}"


def main():
    detect_rows = read_csv(DETECT)
    background_rows = read_csv(BACKGROUND)

    detect_header = detect_rows[0]
    background_header = background_rows[0]

    background_by_cr = {}
    for col_idx, header in enumerate(background_header[1:], start=1):
        cr = parse_cr(header)
        if cr is not None:
            background_by_cr[cr] = col_idx

    output_header = ["freq"] + [
        f"{header} - background" for header in detect_header[1:]
    ]

    output_rows = [output_header]
    for detect_row, background_row in zip(detect_rows[1:], background_rows[1:]):
        freq = detect_row[0]
        out = [freq]
        for col_idx, header in enumerate(detect_header[1:], start=1):
            cr = parse_cr(header)
            bg_col_idx = background_by_cr.get(cr)
            detect_value = detect_row[col_idx] if col_idx < len(detect_row) else ""
            background_value = (
                background_row[bg_col_idx]
                if bg_col_idx is not None and bg_col_idx < len(background_row)
                else ""
            )
            if detect_value == "" or background_value == "":
                out.append("")
            else:
                out.append(fmt_num(float(detect_value) - float(background_value)))
        output_rows.append(out)

    with open(OUTPUT, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerows(output_rows)

    print(f"rows={len(output_rows)} cols={len(output_header)}")
    print(os.path.abspath(OUTPUT))


if __name__ == "__main__":
    main()
