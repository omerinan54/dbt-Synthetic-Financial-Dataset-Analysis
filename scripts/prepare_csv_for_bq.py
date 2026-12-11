"""Prepare PaySim CSV for Google BigQuery loading.

Supports two modes:
- gzip: Compresses the full CSV (~493 MB -> ~130 MB) into data/ for GCS + bq load.
- split: Splits the CSV into ~80 MB chunks with headers in data/chunks/ for
         BigQuery Web UI or local bq load without GCS (Sandbox-friendly).
"""

import argparse
import gzip
import shutil
from pathlib import Path

DEFAULT_INPUT = Path(__file__).resolve().parent.parent / "PS_20174392719_1491204439457_log.csv"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def create_gzip(input_path: Path, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{input_path.name}.gz"
    with input_path.open("rb") as f_in, gzip.open(out_path, "wb", compresslevel=6) as f_out:
        shutil.copyfileobj(f_in, f_out, length=1024 * 1024)
    print(f"Gzip oluşturuldu: {out_path} ({out_path.stat().st_size / (1024 * 1024):.1f} MB)")
    return out_path


def split_csv(input_path: Path, chunks_dir: Path, max_mb: int = 80) -> list[Path]:
    chunks_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = max_mb * 1024 * 1024
    created_files: list[Path] = []

    with input_path.open("r", encoding="utf-8", newline="") as f_in:
        header = f_in.readline()
        if not header:
            raise ValueError("CSV dosyası boş.")

        part_idx = 1
        current_bytes = 0
        out_path = chunks_dir / f"paysim_part_{part_idx:03d}.csv"
        f_out = out_path.open("w", encoding="utf-8", newline="")
        f_out.write(header)
        current_bytes += len(header.encode("utf-8"))
        created_files.append(out_path)

        try:
            for line in f_in:
                line_bytes = len(line.encode("utf-8"))
                if current_bytes + line_bytes > max_bytes:
                    f_out.close()
                    part_idx += 1
                    out_path = chunks_dir / f"paysim_part_{part_idx:03d}.csv"
                    f_out = out_path.open("w", encoding="utf-8", newline="")
                    f_out.write(header)
                    current_bytes = len(header.encode("utf-8"))
                    created_files.append(out_path)
                f_out.write(line)
                current_bytes += line_bytes
        finally:
            f_out.close()

    print(f"Toplam {len(created_files)} parça oluşturuldu -> {chunks_dir}")
    for p in created_files:
        print(f"  - {p.name}: {p.stat().st_size / (1024 * 1024):.1f} MB")
    return created_files


def main() -> None:
    parser = argparse.ArgumentParser(description="PaySim CSV dosyasını BigQuery yüklemesi için hazırlar.")
    parser.add_argument("--mode", choices=["gzip", "split", "both"], default="gzip")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--max-mb", type=int, default=80, help="split modunda parça başına maksimum MB")
    args = parser.parse_args()

    if not args.input.exists():
        raise FileNotFoundError(f"Girdi dosyası bulunamadı: {args.input}")

    if args.mode in ("gzip", "both"):
        create_gzip(args.input, DATA_DIR)
    if args.mode in ("split", "both"):
        split_csv(args.input, DATA_DIR / "chunks", max_mb=args.max_mb)


if __name__ == "__main__":
    main()
