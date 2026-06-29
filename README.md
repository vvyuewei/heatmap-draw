# Heatmap Draw

Publication-style readability heatmap drawing tools for CSV data.

## Install

```bash
git clone https://github.com/vvyuewei/heatmap-draw.git
cd heatmap-draw
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## GUI

On Windows, double-click:

```text
start_readability_heatmap_gui.bat
```

Then choose a CSV file, set the columns and plotting options, and click
`Generate heatmap`.

## Command Line

```bash
python plot_readability_heatmap.py ^
  --input "data.csv" ^
  --output-dir output_heatmap ^
  --title "Traditional LC" ^
  --panel-label a ^
  --x-col x ^
  --k-col kmin ^
  --z-col Zi ^
  --threshold 3 ^
  --y-scale log ^
  --high-contrast
```

The script exports PNG, SVG, and PDF versions with a colorbar, plus PNG and SVG
versions without a colorbar.

## Input CSV

Expected columns:

- `x`: sensor state
- `kmin` or `k`: coupling coefficient
- `Zi`: readability value, or S11 dB when using `--convert-from-s11db`

Useful options:

- `--y-scale log` or `--y-scale linear`
- `--vmin`, `--vmax`, `--vcenter`, `--vmax-percentile`
- `--cmap`
- `--high-contrast`

