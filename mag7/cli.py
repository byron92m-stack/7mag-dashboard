"""Command line interface for the Mag7 project.

Examples:
    python -m mag7 list
    python -m mag7 fetch NVDA --refresh
    python -m mag7 fetch NVDA --quarters-only
    python -m mag7 build NVDA
    python -m mag7 validate NVDA
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from mag7 import paths
from mag7.config import Company, get_company, load_companies


def _require_implemented(company: Company) -> None:
    if not company.implemented:
        raise SystemExit(
            f"{company.ticker} está registrada en config/companies.yaml, pero su "
            "adaptador aún no está implementado (Fase 3)."
        )


def cmd_list(_: argparse.Namespace) -> int:
    for company in load_companies().values():
        status = "implemented" if company.implemented else "registered"
        print(f"{company.ticker:<6} {company.name:<30} CIK {company.cik}  {status}")
    print(f"{'MAG7':<6} {'Comparison (TTM)':<30} {'':<10}  available")
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    company = get_company(args.ticker)
    _require_implemented(company)
    if company.ticker != "NVDA":
        raise SystemExit(f"No hay adaptador de fetch para {company.ticker} todavía.")

    flags = []
    if args.refresh:
        flags.append("--refresh")
    if args.offline:
        flags.append("--offline")

    if company.ticker == "NVDA":
        if not args.quarters_only:
            from mag7.companies.nvda import annual

            annual.main(flags)
        if not args.annual_only:
            from mag7.companies.nvda import quarterly

            quarterly.main(flags)
    elif company.ticker == "AAPL":
        if not args.quarters_only:
            from mag7.companies.aapl import annual

            annual.main(flags)
        if not args.annual_only:
            from mag7.companies.aapl import quarterly

            quarterly.main(flags)
    elif company.ticker == "MSFT":
        if not args.quarters_only:
            from mag7.companies.msft import annual

            annual.main(flags)
        if not args.annual_only:
            from mag7.companies.msft import quarterly

            quarterly.main(flags)
    elif company.ticker == "GOOGL":
        if not args.quarters_only:
            from mag7.companies.googl import annual

            annual.main(flags)
        if not args.annual_only:
            from mag7.companies.googl import quarterly

            quarterly.main(flags)
    elif company.ticker == "AMZN":
        if not args.quarters_only:
            from mag7.companies.amzn import annual

            annual.main(flags)
        if not args.annual_only:
            from mag7.companies.amzn import quarterly

            quarterly.main(flags)
    elif company.ticker == "META":
        if not args.quarters_only:
            from mag7.companies.meta import annual

            annual.main(flags)
        if not args.annual_only:
            from mag7.companies.meta import quarterly

            quarterly.main(flags)
    elif company.ticker == "TSLA":
        if not args.quarters_only:
            from mag7.companies.tsla import annual

            annual.main(flags)
        if not args.annual_only:
            from mag7.companies.tsla import quarterly

            quarterly.main(flags)
    else:
        raise SystemExit(f"No hay adaptador de fetch para {company.ticker} todavía.")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    company = get_company(args.ticker)
    _require_implemented(company)
    if company.ticker == "NVDA":
        from mag7.render.nvda import render

        render(
            data_dir=args.data_dir,
            out_path=args.output or paths.dashboard_path(company.ticker),
            price_path=args.price,
        )
    elif company.ticker in {"AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA"}:
        from mag7.render.company import render

        render(
            company.ticker,
            data_dir=args.data_dir,
            out_path=args.output or paths.dashboard_path(company.ticker),
            price_path=args.price,
        )
    else:
        raise SystemExit(f"No hay renderer para {company.ticker} todavía.")
    return 0


def cmd_price(args: argparse.Namespace) -> int:
    company = get_company(args.ticker)
    _require_implemented(company)
    if company.ticker == "NVDA":
        from mag7.companies.nvda.price import main as price_main
    elif company.ticker == "AAPL":
        from mag7.companies.aapl.price import main as price_main
    elif company.ticker == "MSFT":
        from mag7.companies.msft.price import main as price_main
    elif company.ticker == "GOOGL":
        from mag7.companies.googl.price import main as price_main
    elif company.ticker == "AMZN":
        from mag7.companies.amzn.price import main as price_main
    elif company.ticker == "META":
        from mag7.companies.meta.price import main as price_main
    elif company.ticker == "TSLA":
        from mag7.companies.tsla.price import main as price_main
    else:
        raise SystemExit(f"No hay fetcher de precio para {company.ticker} todavía.")
    return price_main()


def cmd_compare(args: argparse.Namespace) -> int:
    from mag7.render.compare import render

    render(args.output)
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    company = get_company(args.ticker)
    _require_implemented(company)
    failures = 0
    for label, path in (
        ("annual", paths.annual_path(company.ticker)),
        ("quarters", paths.quarters_path(company.ticker)),
    ):
        if not path.exists():
            print(f"⚠️  {label}: missing {path}")
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        validation = payload.get("validation", {})
        ok = validation.get("ok", False)
        checks = validation.get("checks", [])
        print(f"{'✅' if ok else '❌'} {label}: {path}")
        for check in checks:
            print(
                f"   {'✅' if check.get('ok') else '❌'} "
                f"{check.get('name')}: {check.get('detail', '')}"
            )
        for warning in validation.get("warnings", []):
            print(f"   ⚠️  {warning}")
        failures += 0 if ok else 1
    return 0 if failures == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mag7", description="Mag7 financial dashboards")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="list registered companies")
    p_list.set_defaults(func=cmd_list)

    p_fetch = sub.add_parser("fetch", help="download and normalize SEC data")
    p_fetch.add_argument("ticker")
    p_fetch.add_argument("--refresh", action="store_true")
    p_fetch.add_argument("--offline", action="store_true")
    scope = p_fetch.add_mutually_exclusive_group()
    scope.add_argument("--annual-only", action="store_true")
    scope.add_argument("--quarters-only", action="store_true")
    p_fetch.set_defaults(func=cmd_fetch)

    p_build = sub.add_parser("build", help="render the self-contained HTML")
    p_build.add_argument("ticker")
    p_build.add_argument("--data-dir", type=Path, default=paths.DATA_DIR)
    p_build.add_argument("--output", type=Path, default=None)
    p_build.add_argument("--price", type=Path, default=None)
    p_build.set_defaults(func=cmd_build)

    p_price = sub.add_parser("price", help="refresh the market price snapshot")
    p_price.add_argument("ticker")
    p_price.set_defaults(func=cmd_price)

    p_compare = sub.add_parser("compare", help="build the Mag7 TTM comparison dashboard")
    p_compare.add_argument("--output", type=Path, default=paths.comparison_dashboard_path())
    p_compare.set_defaults(func=cmd_compare)

    p_validate = sub.add_parser("validate", help="print stored validation checks")
    p_validate.add_argument("ticker")
    p_validate.set_defaults(func=cmd_validate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
