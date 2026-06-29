import csv


CSV_IN = "reader_shortkr_header_edit.csv"
TXT_IN = "reader_shortkr_header_edit.txt"


def replace_first_row(path, delimiter):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, delimiter=delimiter))
    rows[0] = [value.replace("Cs=8", "Cs=10") for value in rows[0]]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, delimiter=delimiter, lineterminator="\n").writerows(rows)
    return rows[0]


def main():
    csv_header = replace_first_row(CSV_IN, ",")
    txt_header = replace_first_row(TXT_IN, "\t")
    print("csv_header_first_8=", csv_header[:8])
    print("csv_header_last_5=", csv_header[-5:])
    print("txt_header_first_8=", txt_header[:8])
    print("txt_header_last_5=", txt_header[-5:])


if __name__ == "__main__":
    main()
