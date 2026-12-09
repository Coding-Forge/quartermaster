"""Quartermaster synthetic data generator.

All output is fictitious. Do not seed with real program, supplier, or part data.
"""
import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic DIB sustainment data")
    parser.add_argument("--suppliers", type=int, default=500)
    parser.add_argument("--parts", type=int, default=10000)
    parser.add_argument("--programs", type=int, default=8)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path("data/output"))
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    # TODO: generate Program, Supplier, Part, BOM, PurchaseOrder, MaintenanceEvent, Contract
    print(f"[TODO] Generate {args.programs} programs, {args.suppliers} suppliers, {args.parts} parts -> {args.out}")


if __name__ == "__main__":
    main()
