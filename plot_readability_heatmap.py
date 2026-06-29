#!/usr/bin/env python
"""Plot a publication-style readability heatmap from a CSV table."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LogNorm, Normalize, TwoSlopeNorm
from scipy.interpolate import griddata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot a readability heatmap from scattered x-k-Z CSV data."
    )
    parser.add_argument("--input", required=True, help="Input CSV file.")
    parser.add_argument("--output-dir", default="output_heatmap", help="Output folder.")
    parser.add_argument("--title", default="Traditional LC", help="Figure title.")
    parser.add_argument("--panel-label", default="a", help="Panel label, e.g. a.")
    parser.add_argument("--x-col", default="x", help="Column used as sensor state x.")
    parser.add_argument(
        "--k-col",
        default=None,
        help="Column used as coupling coefficient k. If omitted, try kmin then k.",
    )
    parser.add_argument("--z-col", default="Zi", help="Column used as readability Z.")
    parser.add_argument(
        "--convert-from-s11db",
        action="store_true",
        help="Treat z-col as S11_dB and convert by Z = Zi / -0.05.",
    )
    parser.add_argument("--threshold", type=float, default=3.0, help="Readable threshold.")
    parser.add_argument(
        "--y-scale",
        choices=("log", "linear"),
        default="log",
        help="Y axis scale. Use log for k spanning orders of magnitude, linear otherwise.",
    )
    parser.add_argument("--x-scale-factor", type=float, default=1.0, help="Visual x multiplier.")
    parser.add_argument("--cmap", default="RdYlBu_r", help="Matplotlib colormap name.")
    parser.add_argument("--grid-nx", type=int, default=260, help="Interpolated x grid size.")
    parser.add_argument("--grid-ny", type=int, default=220, help="Interpolated k grid size.")
    parser.add_argument(
        "--interp-method",
        choices=("cubic", "linear", "nearest"),
        default="cubic",
        help="Primary scipy.griddata interpolation method.",
    )
    parser.add_argument(
        "--high-contrast",
        action="store_true",
        help="Use TwoSlopeNorm centered at threshold unless --norm is specified.",
    )
    parser.add_argument(
        "--norm",
        choices=("auto", "linear", "twoslope", "log"),
        default="auto",
        help="Color normalization. auto uses twoslope when --high-contrast is set.",
    )
    parser.add_argument("--vmin", type=float, default=None, help="Color minimum.")
    parser.add_argument("--vmax", type=float, default=None, help="Color maximum.")
    parser.add_argument(
        "--vcenter",
        type=float,
        default=None,
        help="Center value for twoslope normalization. Defaults to threshold.",
    )
    parser.add_argument(
        "--vmax-percentile",
        type=float,
        default=None,
        help="Use this Z percentile as color maximum, e.g. 92.",
    )
    parser.add_argument(
        "--with-colorbar",
        action="store_true",
        help="Kept for command compatibility. Both colorbar and no-colorbar versions are saved.",
    )
    parser.add_argument(
        "--no-colorbar-only",
        action="store_true",
        help="Only save the no-colorbar version.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=300,
        help="DPI for PNG output.",
    )
    return parser.parse_args()


def read_csv_flexible(path: Path) -> pd.DataFrame:
    errors: list[str] = []
    for encoding in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        try:
            return pd.read_csv(path, sep=None, engine="python", encoding=encoding)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{encoding}: {exc}")
    joined = "\n".join(errors)
    raise ValueError(f"Failed to read CSV with common encodings:\n{joined}")


def choose_k_col(df: pd.DataFrame, requested: str | None) -> str:
    if requested:
        require_column(df, requested, "k")
        return requested
    for candidate in ("kmin", "k"):
        if candidate in df.columns:
            return candidate
    raise ValueError("Missing k column. Specify --k-col, or include kmin/k in the CSV.")


def require_column(df: pd.DataFrame, column: str, label: str) -> None:
    if column not in df.columns:
        cols = ", ".join(str(c) for c in df.columns)
        raise ValueError(f"Missing {label} column '{column}'. Available columns: {cols}")


def finite_range(values: np.ndarray) -> tuple[float, float]:
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        raise ValueError("No finite values were found.")
    return float(np.nanmin(finite)), float(np.nanmax(finite))


def build_grid(
    x: np.ndarray,
    k: np.ndarray,
    z: np.ndarray,
    y_scale: str,
    nx: int,
    ny: int,
    method: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    y = np.log10(k) if y_scale == "log" else k
    x_grid = np.linspace(float(np.min(x)), float(np.max(x)), nx)
    if y_scale == "log":
        y_grid = np.linspace(float(np.min(y)), float(np.max(y)), ny)
        k_grid = np.power(10.0, y_grid)
    else:
        y_grid = np.linspace(float(np.min(y)), float(np.max(y)), ny)
        k_grid = y_grid

    xi, yi = np.meshgrid(x_grid, y_grid)
    points = np.column_stack([x, y])
    try:
        zi = griddata(points, z, (xi, yi), method=method)
    except Exception as exc:  # noqa: BLE001
        if method == "nearest":
            raise
        print(f"Warning: {method} interpolation failed ({exc}); trying linear/nearest.")
        zi = np.full_like(xi, np.nan, dtype=float)

    for fallback in ("linear", "nearest"):
        if not np.isnan(zi).any():
            break
        try:
            fallback_zi = griddata(points, z, (xi, yi), method=fallback)
        except Exception as exc:  # noqa: BLE001
            if fallback == "nearest":
                raise
            print(f"Warning: {fallback} interpolation failed ({exc}); trying nearest.")
            continue
        zi = np.where(np.isnan(zi), fallback_zi, zi)

    zmin, zmax = finite_range(z)
    zi = np.clip(zi, zmin, zmax)
    x_plot, k_plot = np.meshgrid(x_grid, k_grid)
    return x_plot, k_plot, zi


def resolve_color_limits(
    z: np.ndarray,
    zi: np.ndarray,
    threshold: float,
    high_contrast: bool,
    norm_name: str,
    vmin_arg: float | None,
    vmax_arg: float | None,
    vcenter_arg: float | None,
    vmax_percentile: float | None,
) -> tuple[np.ndarray, Normalize]:
    data_min, data_max = finite_range(z)
    vmin = data_min if vmin_arg is None else vmin_arg

    if vmax_arg is not None:
        vmax = vmax_arg
    elif vmax_percentile is not None:
        vmax = float(np.nanpercentile(z, vmax_percentile))
    elif high_contrast:
        vmax = float(np.nanpercentile(z, 92))
    else:
        vmax = data_max

    if not np.isfinite(vmin) or not np.isfinite(vmax):
        raise ValueError("Color limits must be finite.")
    if vmax <= vmin:
        raise ValueError(f"Invalid color range: vmin={vmin} must be smaller than vmax={vmax}.")

    zi_plot = np.clip(zi, vmin, vmax)
    selected_norm = "twoslope" if norm_name == "auto" and high_contrast else norm_name
    selected_norm = "linear" if selected_norm == "auto" else selected_norm

    if selected_norm == "twoslope":
        vcenter = threshold if vcenter_arg is None else vcenter_arg
        if vmin < vcenter < vmax:
            return zi_plot, TwoSlopeNorm(vmin=vmin, vcenter=vcenter, vmax=vmax)
        print(
            f"Warning: vcenter={vcenter:g} is outside color range "
            f"[{vmin:g}, {vmax:g}], using linear norm."
        )
        return zi_plot, Normalize(vmin=vmin, vmax=vmax)

    if selected_norm == "log":
        if vmin <= 0:
            raise ValueError("--norm log requires --vmin > 0 and positive Z values.")
        return zi_plot, LogNorm(vmin=vmin, vmax=vmax)

    return zi_plot, Normalize(vmin=vmin, vmax=vmax)


def style_axes(ax: plt.Axes) -> None:
    for spine in ax.spines.values():
        spine.set_linewidth(0.9)
    ax.tick_params(axis="both", which="both", labelsize=7.2, width=0.8, length=3)


def add_threshold_annotation(
    ax: plt.Axes,
    x_grid: np.ndarray,
    k_grid: np.ndarray,
    zi: np.ndarray,
    threshold: float,
) -> None:
    zmin = float(np.nanmin(zi))
    zmax = float(np.nanmax(zi))
    if zmin <= threshold <= zmax:
        contour = ax.contour(
            x_grid,
            k_grid,
            zi,
            levels=[threshold],
            colors="black",
            linewidths=1.0,
        )
        try:
            ax.clabel(contour, fmt={threshold: f"Z = {threshold:g}"}, fontsize=7.2, inline=True)
        except Exception:
            pass
    else:
        text = f"Z > {threshold:g} all" if zmin > threshold else f"Z < {threshold:g} all"
        ax.text(
            0.97,
            0.06,
            text,
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=7.2,
            color="black",
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.7, "pad": 1.2},
        )


def draw_one(
    output_base: Path,
    suffix: str,
    formats: tuple[str, ...],
    x_grid: np.ndarray,
    k_grid: np.ndarray,
    zi_plot: np.ndarray,
    zi_raw: np.ndarray,
    norm: Normalize,
    args: argparse.Namespace,
    with_colorbar: bool,
) -> list[Path]:
    figsize = (3.6, 2.9) if with_colorbar else (3.15, 2.45)
    fig, ax = plt.subplots(figsize=figsize, dpi=args.dpi)
    mesh = ax.pcolormesh(
        x_grid * args.x_scale_factor,
        k_grid,
        zi_plot,
        shading="auto",
        cmap=args.cmap,
        norm=norm,
    )
    ax.set_title(args.title, fontsize=9.5, fontweight="bold", pad=5)
    ax.set_xlabel("Sensor state x", fontsize=8.2)
    ax.set_ylabel("Coupling coefficient k", fontsize=8.2)
    if args.y_scale == "log":
        ax.set_yscale("log")
    style_axes(ax)
    add_threshold_annotation(ax, x_grid * args.x_scale_factor, k_grid, zi_raw, args.threshold)

    ax.text(
        0.02,
        0.98,
        args.panel_label,
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=10.5,
        fontweight="bold",
    )
    ax.text(
        0.62,
        0.88,
        "Readable",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=7.5,
    )
    ax.text(
        0.62,
        0.12,
        "Unreadable",
        transform=ax.transAxes,
        ha="center",
        va="center",
        fontsize=7.5,
    )
    ax.text(
        0.04,
        0.06,
        r"$k_{\mathrm{read}}$",
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=7.5,
    )

    if with_colorbar:
        cbar = fig.colorbar(mesh, ax=ax, pad=0.03, fraction=0.055)
        cbar.set_label("Normalized readability Z", fontsize=7.5)
        cbar.ax.tick_params(labelsize=7.2, width=0.8, length=2.5)

    fig.tight_layout(pad=0.7)
    written: list[Path] = []
    for fmt in formats:
        out = output_base.with_name(output_base.name + suffix).with_suffix(f".{fmt}")
        fig.savefig(out, dpi=args.dpi if fmt == "png" else None, bbox_inches="tight")
        written.append(out)
    plt.close(fig)
    return written


def main() -> int:
    args = parse_args()
    input_path = Path(args.input).expanduser().resolve()
    if not input_path.exists():
        print(f"Error: input file does not exist: {input_path}", file=sys.stderr)
        return 2

    try:
        df = read_csv_flexible(input_path)
        require_column(df, args.x_col, "x")
        k_col = choose_k_col(df, args.k_col)
        require_column(df, args.z_col, "z")

        work = df[[args.x_col, k_col, args.z_col]].copy()
        work.columns = ["x", "k", "z"]
        for col in ("x", "k", "z"):
            work[col] = pd.to_numeric(work[col], errors="coerce")
        work = work.dropna(subset=["x", "k", "z"])
        if work.empty:
            raise ValueError("No valid numeric x/k/Z rows remain after cleaning.")
        if (work["k"] <= 0).any():
            bad = int((work["k"] <= 0).sum())
            raise ValueError(f"k must be > 0. Found {bad} non-positive rows.")

        if args.convert_from_s11db:
            work["z"] = work["z"] / -0.05

        if work["z"].isna().all():
            raise ValueError("Z values are all empty.")

        work = work.groupby(["x", "k"], as_index=False)["z"].mean()
        x = work["x"].to_numpy(float)
        k = work["k"].to_numpy(float)
        z = work["z"].to_numpy(float)
        if len(work) < 3 and args.interp_method != "nearest":
            raise ValueError("At least 3 unique points are required for linear/cubic interpolation.")

        x_grid, k_grid, zi = build_grid(
            x=x,
            k=k,
            z=z,
            y_scale=args.y_scale,
            nx=args.grid_nx,
            ny=args.grid_ny,
            method=args.interp_method,
        )
        zi_plot, norm = resolve_color_limits(
            z=z,
            zi=zi,
            threshold=args.threshold,
            high_contrast=args.high_contrast,
            norm_name=args.norm,
            vmin_arg=args.vmin,
            vmax_arg=args.vmax,
            vcenter_arg=args.vcenter,
            vmax_percentile=args.vmax_percentile,
        )

        output_dir = Path(args.output_dir).expanduser().resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        output_base = output_dir / f"{input_path.stem}_readability_heatmap"
        outputs: list[Path] = []
        if not args.no_colorbar_only:
            outputs.extend(
                draw_one(
                    output_base,
                    "",
                    ("png", "svg", "pdf"),
                    x_grid,
                    k_grid,
                    zi_plot,
                    zi,
                    norm,
                    args,
                    with_colorbar=True,
                )
            )
        outputs.extend(
            draw_one(
                output_base,
                "_nocolorbar",
                ("png", "svg"),
                x_grid,
                k_grid,
                zi_plot,
                zi,
                norm,
                args,
                with_colorbar=False,
            )
        )

        zmin, zmax = finite_range(z)
        print(f"Input: {input_path}")
        print(f"x range: {np.min(x):.6g} to {np.max(x):.6g}")
        print(f"k range: {np.min(k):.6g} to {np.max(k):.6g}")
        print(f"Z range: {zmin:.6g} to {zmax:.6g}")
        print(f"Y scale: {args.y_scale}")
        print(f"Color range: {norm.vmin:.6g} to {norm.vmax:.6g}")
        print(f"Unreadable points Z < {args.threshold:g}: {int(np.sum(z < args.threshold))} / {len(z)}")
        print(f"Readable points Z >= {args.threshold:g}: {int(np.sum(z >= args.threshold))} / {len(z)}")
        print("Outputs:")
        for out in outputs:
            print(f"  {out}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
