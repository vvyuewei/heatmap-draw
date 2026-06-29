import csv
import os
import re


FILES = [
    ("cr8_separated.csv", "cr8_origin.txt"),
    ("lc_separated.csv", "lc_origin.txt"),
    ("as_separated.csv", "as_origin.txt"),
    ("s_separated.csv", "s_origin.txt"),
    ("bg_detect_separated.csv", "bg_detect_origin.txt"),
    ("background_separated.csv", "background_origin.txt"),
    ("bg_detect_minus_background.csv", "bg_detect_minus_background_origin.txt"),
]


def clean_header(text, index):
    text = text.strip()
    if index == 0:
        return "Frequency"
    text = text.replace(",", "")
    text = re.sub(r"\s+", " ", text)
    text = text.replace(" - background", "_minus_background")
    return text


def convert(path, out_path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))

    rows[0] = [clean_header(value, i) for i, value in enumerate(rows[0])]
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerows(rows)
    return out_path, len(rows), len(rows[0])


def main():
    for path, out_path in FILES:
        out_path, row_count, col_count = convert(path, out_path)
        print(f"{os.path.basename(out_path)} rows={row_count} cols={col_count}")


if __name__ == "__main__":
    main()
