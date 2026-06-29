import argparse
import html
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


def idx_to_col(idx):
    idx += 1
    out = ""
    while idx:
        idx, rem = divmod(idx - 1, 26)
        out = chr(65 + rem) + out
    return out


def read_shared_strings(zf):
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    strings = []
    for si in root.findall(NS + "si"):
        strings.append("".join((t.text or "") for t in si.iter(NS + "t")))
    return strings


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
    text = f"{value:.15g}"
    return text


def write_cell(row_num, col_idx, value):
    ref = f"{idx_to_col(col_idx)}{row_num}"
    if value is None:
        return ""
    if isinstance(value, str):
        return (
            f'<c r="{ref}" t="inlineStr"><is><t>'
            f"{html.escape(value)}"
            f"</t></is></c>"
        )
    return f'<c r="{ref}"><v>{fmt_num(value)}</v></c>'


def write_row(row_num, values):
    cells = "".join(write_cell(row_num, i, value) for i, value in enumerate(values))
    return f'<row r="{row_num}">{cells}</row>'


def build_sheet_xml(rows):
    max_row = len(rows)
    max_col = max(len(row) for row in rows)
    dim = f"A1:{idx_to_col(max_col - 1)}{max_row}"
    body = "".join(write_row(i + 1, row) for i, row in enumerate(rows))
    cols = (
        '<cols>'
        '<col min="1" max="1" width="14" customWidth="1"/>'
        f'<col min="2" max="{max_col}" width="18" customWidth="1"/>'
        '</cols>'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<dimension ref="{dim}"/>'
        '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
        'activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft"/></sheetView></sheetViews>'
        f"{cols}<sheetData>{body}</sheetData>"
        '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>'
        '</worksheet>'
    )


def write_xlsx(path, sheet_rows):
    sheet_xml = build_sheet_xml(sheet_rows)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            '</Types>',
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>',
        )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Separated" sheetId="1" r:id="rId1"/></sheets>'
            '</workbook>',
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>',
        )
        zf.writestr(
            "xl/styles.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="1"><fill><patternFill patternType="none"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
            '</styleSheet>',
        )
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="source.xlsx")
    parser.add_argument("--output", default="Cr8_ks0.01_freq_scan_dB_S11_separated.xlsx")
    parser.add_argument(
        "--layout",
        choices=["cr_ks_freq_db", "ks_kc_freq_db", "kr_ks_kc_freq_db", "kr_freq_db"],
        default="cr_ks_freq_db",
    )
    args = parser.parse_args()

    rows = read_sheet_rows(args.source)
    header = next(rows)
    data = defaultdict(dict)
    all_freqs = set()
    for row in rows:
        min_cols = 3 if args.layout == "kr_freq_db" else 5 if args.layout == "kr_ks_kc_freq_db" else 4
        if len(row) < min_cols or not row[0]:
            continue
        if args.layout == "ks_kc_freq_db":
            ks = float(row[0])
            kc = float(row[1])
            cr = (1 + kc) * 10
            key = (round(cr, 12), ks)
            freq = float(row[2])
            db = float(row[3])
        elif args.layout == "kr_ks_kc_freq_db":
            kr = float(row[0])
            ks = float(row[1])
            kc = float(row[2])
            cr = (1 + kr) * 10
            cs = (1 + kc) * 10
            key = (round(cr, 12), round(cs, 12), ks)
            freq = float(row[3])
            db = float(row[4])
        elif args.layout == "kr_freq_db":
            kr = float(row[0])
            cr = (1 + kr) * 10
            key = (round(cr, 12),)
            freq = float(row[1])
            db = float(row[2])
        else:
            cr = float(row[0])
            ks = float(row[1])
            key = (round(cr, 12), ks)
            freq = float(row[2])
            db = float(row[3])
        data[key][freq] = db
        all_freqs.add(freq)

    keys = sorted(data)
    freqs = sorted(all_freqs)
    output_rows = []
    if args.layout == "kr_ks_kc_freq_db":
        output_rows.append(
            ["freq"] + [f"Cr={cr:g}, Cs={cs:g}, ks={ks:.3f} dB" for cr, cs, ks in keys]
        )
    elif args.layout == "kr_freq_db":
        output_rows.append(["freq"] + [f"Cr={cr:g} dB" for (cr,) in keys])
    else:
        output_rows.append(["freq"] + [f"Cr={cr:g}, ks={ks:.3f} dB" for cr, ks in keys])
    for freq in freqs:
        output_rows.append([freq] + [data[key].get(freq) for key in keys])

    write_xlsx(args.output, output_rows)
    print(f"source_header={header}")
    print(f"series={len(keys)}")
    if args.layout == "kr_ks_kc_freq_db":
        print(
            "series_order="
            + ", ".join(f"Cr={cr:g}/Cs={cs:g}/ks={ks:.3f}" for cr, cs, ks in keys)
        )
    elif args.layout == "kr_freq_db":
        print("series_order=" + ", ".join(f"Cr={cr:g}" for (cr,) in keys))
    else:
        print("series_order=" + ", ".join(f"Cr={cr:g}/ks={ks:.3f}" for cr, ks in keys))
    print(f"freq_points={len(freqs)}")
    print(f"rows={len(output_rows)} cols={len(output_rows[0])}")
    print(os.path.abspath(args.output))


if __name__ == "__main__":
    main()
