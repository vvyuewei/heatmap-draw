#!/usr/bin/env python
"""Small Tkinter GUI for plot_readability_heatmap.py."""

from __future__ import annotations

import csv
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


APP_DIR = Path(__file__).resolve().parent
SCRIPT_PATH = APP_DIR / "plot_readability_heatmap.py"


class HeatmapGUI(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Readability Heatmap")
        self.geometry("880x690")
        self.minsize(820, 620)

        self.input_path = tk.StringVar()
        self.output_dir = tk.StringVar(value=str(APP_DIR / "output_heatmap"))
        self.title_text = tk.StringVar(value="Traditional LC")
        self.panel_label = tk.StringVar(value="a")
        self.x_col = tk.StringVar(value="x")
        self.k_col = tk.StringVar(value="kmin")
        self.z_col = tk.StringVar(value="Zi")
        self.threshold = tk.StringVar(value="3")
        self.y_scale = tk.StringVar(value="log")
        self.x_scale_factor = tk.StringVar(value="1")
        self.cmap = tk.StringVar(value="RdYlBu_r")
        self.interp_method = tk.StringVar(value="cubic")
        self.norm = tk.StringVar(value="auto")
        self.vmin = tk.StringVar()
        self.vmax = tk.StringVar()
        self.vcenter = tk.StringVar()
        self.vmax_percentile = tk.StringVar()
        self.grid_nx = tk.StringVar(value="260")
        self.grid_ny = tk.StringVar(value="220")
        self.dpi = tk.StringVar(value="300")
        self.high_contrast = tk.BooleanVar(value=True)
        self.convert_from_s11db = tk.BooleanVar(value=False)
        self.no_colorbar_only = tk.BooleanVar(value=False)

        self.column_combos: list[ttk.Combobox] = []
        self.run_button: ttk.Button | None = None
        self.open_button: ttk.Button | None = None
        self.last_output_dir: Path | None = None

        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ttk.Frame(self, padding=(14, 12, 14, 6))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(1, weight=1)

        ttk.Label(header, text="CSV file").grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Entry(header, textvariable=self.input_path).grid(row=0, column=1, sticky="ew")
        ttk.Button(header, text="Browse...", command=self.browse_input).grid(
            row=0, column=2, padx=(8, 0)
        )

        ttk.Label(header, text="Output").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=(8, 0))
        ttk.Entry(header, textvariable=self.output_dir).grid(row=1, column=1, sticky="ew", pady=(8, 0))
        ttk.Button(header, text="Browse...", command=self.browse_output).grid(
            row=1, column=2, padx=(8, 0), pady=(8, 0)
        )

        body = ttk.PanedWindow(self, orient=tk.VERTICAL)
        body.grid(row=1, column=0, sticky="nsew", padx=14, pady=8)

        settings = ttk.Frame(body)
        settings.columnconfigure(0, weight=1)
        settings.columnconfigure(1, weight=1)
        body.add(settings, weight=3)

        left = ttk.LabelFrame(settings, text="Data and labels", padding=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        right = ttk.LabelFrame(settings, text="Scale and colors", padding=12)
        right.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        self._add_entry(left, 0, "Figure title", self.title_text)
        self._add_entry(left, 1, "Panel label", self.panel_label)
        self._add_combo(left, 2, "x column", self.x_col, [])
        self._add_combo(left, 3, "k column", self.k_col, [])
        self._add_combo(left, 4, "Z column", self.z_col, [])
        self._add_entry(left, 5, "Threshold", self.threshold)
        self._add_entry(left, 6, "x scale factor", self.x_scale_factor)
        ttk.Checkbutton(
            left,
            text="Convert Zi from S11 dB: Z = Zi / -0.05",
            variable=self.convert_from_s11db,
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Checkbutton(
            left,
            text="Only export no-colorbar version",
            variable=self.no_colorbar_only,
        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(4, 0))

        self._add_combo(right, 0, "Y axis scale", self.y_scale, ["log", "linear"])
        self._add_combo(right, 1, "Colormap", self.cmap, ["RdYlBu_r", "viridis", "plasma", "magma", "turbo"])
        self._add_combo(right, 2, "Interpolation", self.interp_method, ["cubic", "linear", "nearest"])
        self._add_combo(right, 3, "Color norm", self.norm, ["auto", "linear", "twoslope", "log"])
        self._add_entry(right, 4, "Color vmin", self.vmin)
        self._add_entry(right, 5, "Color vmax", self.vmax)
        self._add_entry(right, 6, "Color center", self.vcenter)
        self._add_entry(right, 7, "vmax percentile", self.vmax_percentile)
        ttk.Checkbutton(
            right,
            text="High contrast centered at threshold",
            variable=self.high_contrast,
        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(10, 0))

        advanced = ttk.LabelFrame(settings, text="Resolution", padding=12)
        advanced.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        for col in range(6):
            advanced.columnconfigure(col, weight=1)
        self._add_inline_entry(advanced, 0, "Grid nx", self.grid_nx)
        self._add_inline_entry(advanced, 2, "Grid ny", self.grid_ny)
        self._add_inline_entry(advanced, 4, "PNG dpi", self.dpi)

        log_frame = ttk.LabelFrame(body, text="Run log", padding=8)
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)
        body.add(log_frame, weight=2)
        self.log = tk.Text(log_frame, wrap="word", height=10)
        self.log.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=scrollbar.set)

        footer = ttk.Frame(self, padding=(14, 0, 14, 14))
        footer.grid(row=2, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        self.open_button = ttk.Button(footer, text="Open output folder", command=self.open_output_folder)
        self.open_button.grid(row=0, column=1, padx=(0, 8))
        self.run_button = ttk.Button(footer, text="Generate heatmap", command=self.run_heatmap)
        self.run_button.grid(row=0, column=2)

    def _add_entry(self, parent: ttk.Frame, row: int, label: str, variable: tk.StringVar) -> None:
        parent.columnconfigure(1, weight=1)
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=4)

    def _add_combo(
        self,
        parent: ttk.Frame,
        row: int,
        label: str,
        variable: tk.StringVar,
        values: list[str],
    ) -> None:
        parent.columnconfigure(1, weight=1)
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=4, padx=(0, 8))
        combo = ttk.Combobox(parent, textvariable=variable, values=values)
        combo.grid(row=row, column=1, sticky="ew", pady=4)
        if "column" in label:
            self.column_combos.append(combo)

    def _add_inline_entry(
        self,
        parent: ttk.Frame,
        column: int,
        label: str,
        variable: tk.StringVar,
    ) -> None:
        ttk.Label(parent, text=label).grid(row=0, column=column, sticky="w", padx=(0, 6))
        ttk.Entry(parent, textvariable=variable, width=10).grid(
            row=0, column=column + 1, sticky="ew", padx=(0, 16)
        )

    def browse_input(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose CSV file",
            filetypes=[("CSV files", "*.csv"), ("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not path:
            return
        self.input_path.set(path)
        if not self.output_dir.get().strip():
            self.output_dir.set(str(Path(path).resolve().parent / "output_heatmap"))
        self.load_columns(Path(path))

    def browse_output(self) -> None:
        path = filedialog.askdirectory(title="Choose output folder")
        if path:
            self.output_dir.set(path)

    def load_columns(self, path: Path) -> None:
        try:
            headers = self.read_headers(path)
        except Exception as exc:  # noqa: BLE001
            self.append_log(f"Could not read CSV header: {exc}\n")
            return
        for combo in self.column_combos:
            combo.configure(values=headers)
        if "x" in headers:
            self.x_col.set("x")
        if "kmin" in headers:
            self.k_col.set("kmin")
        elif "k" in headers:
            self.k_col.set("k")
        if "Zi" in headers:
            self.z_col.set("Zi")
        elif "Z" in headers:
            self.z_col.set("Z")
        self.append_log("Loaded columns: " + ", ".join(headers) + "\n")

    @staticmethod
    def read_headers(path: Path) -> list[str]:
        for encoding in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
            try:
                with path.open("r", encoding=encoding, newline="") as handle:
                    sample = handle.read(4096)
                    handle.seek(0)
                    dialect = csv.Sniffer().sniff(sample)
                    reader = csv.reader(handle, dialect)
                    return next(reader)
            except Exception:
                continue
        raise ValueError("unsupported encoding or empty file")

    def build_command(self) -> list[str]:
        input_path = self.input_path.get().strip().strip('"')
        if not input_path:
            raise ValueError("Please choose an input CSV file.")
        if not Path(input_path).exists():
            raise ValueError(f"Input file does not exist: {input_path}")
        if not SCRIPT_PATH.exists():
            raise ValueError(f"Plot script does not exist: {SCRIPT_PATH}")

        cmd = [
            sys.executable,
            str(SCRIPT_PATH),
            "--input",
            input_path,
            "--output-dir",
            self.output_dir.get().strip() or str(APP_DIR / "output_heatmap"),
            "--title",
            self.title_text.get().strip() or "Traditional LC",
            "--panel-label",
            self.panel_label.get().strip() or "a",
            "--x-col",
            self.x_col.get().strip() or "x",
            "--z-col",
            self.z_col.get().strip() or "Zi",
            "--threshold",
            self.threshold.get().strip() or "3",
            "--y-scale",
            self.y_scale.get().strip() or "log",
            "--x-scale-factor",
            self.x_scale_factor.get().strip() or "1",
            "--cmap",
            self.cmap.get().strip() or "RdYlBu_r",
            "--interp-method",
            self.interp_method.get().strip() or "cubic",
            "--norm",
            self.norm.get().strip() or "auto",
            "--grid-nx",
            self.grid_nx.get().strip() or "260",
            "--grid-ny",
            self.grid_ny.get().strip() or "220",
            "--dpi",
            self.dpi.get().strip() or "300",
        ]
        if self.k_col.get().strip():
            cmd.extend(["--k-col", self.k_col.get().strip()])
        for option, variable in (
            ("--vmin", self.vmin),
            ("--vmax", self.vmax),
            ("--vcenter", self.vcenter),
            ("--vmax-percentile", self.vmax_percentile),
        ):
            value = variable.get().strip()
            if value:
                cmd.extend([option, value])
        if self.high_contrast.get():
            cmd.append("--high-contrast")
        if self.convert_from_s11db.get():
            cmd.append("--convert-from-s11db")
        if self.no_colorbar_only.get():
            cmd.append("--no-colorbar-only")
        return cmd

    def run_heatmap(self) -> None:
        try:
            cmd = self.build_command()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Cannot run", str(exc))
            return

        self.set_running(True)
        self.log.delete("1.0", "end")
        self.append_log("Running:\n" + subprocess.list2cmdline(cmd) + "\n\n")
        thread = threading.Thread(target=self._run_worker, args=(cmd,), daemon=True)
        thread.start()

    def _run_worker(self, cmd: list[str]) -> None:
        return_code = 1
        try:
            process = subprocess.Popen(
                cmd,
                cwd=str(APP_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert process.stdout is not None
            for line in process.stdout:
                self.after(0, self.append_log, line)
            return_code = process.wait()
        except Exception as exc:  # noqa: BLE001
            self.after(0, self.append_log, f"\nFailed to run: {exc}\n")
        self.after(0, self.finish_run, return_code)

    def finish_run(self, return_code: int) -> None:
        self.set_running(False)
        out_dir = Path(self.output_dir.get().strip() or APP_DIR / "output_heatmap").resolve()
        self.last_output_dir = out_dir
        if return_code == 0:
            self.append_log("\nDone.\n")
            messagebox.showinfo("Done", f"Heatmap files were saved to:\n{out_dir}")
        else:
            self.append_log(f"\nExited with code {return_code}.\n")
            messagebox.showerror("Failed", "The script failed. Check the run log for details.")

    def set_running(self, running: bool) -> None:
        if self.run_button is not None:
            self.run_button.configure(state="disabled" if running else "normal")

    def append_log(self, text: str) -> None:
        self.log.insert("end", text)
        self.log.see("end")

    def open_output_folder(self) -> None:
        path = Path(self.output_dir.get().strip() or APP_DIR / "output_heatmap").resolve()
        path.mkdir(parents=True, exist_ok=True)
        self.last_output_dir = path
        if sys.platform.startswith("win"):
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])


def main() -> None:
    app = HeatmapGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
