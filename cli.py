#!/usr/bin/env python3
"""
CLI entry point for the Candidate Profile Transformer.

Usage:
  python cli.py -i file1.json file2.csv file3.pdf [-c config.json] [--github USERNAME] [-o output.json]
"""
import argparse
import json
import sys
from pathlib import Path

from pipeline import run_pipeline


def main():
    parser = argparse.ArgumentParser(
        prog="transform",
        description="Eightfold Multi-Source Candidate Profile Transformer v2 (Python)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py -i sample_data/ats.json sample_data/recruiter.csv
  python cli.py -i sample_data/ats.json "resume.pdf" -c sample_data/custom_config.json
  python cli.py -i sample_data/notes.txt --github torvalds
  python cli.py -i sample_data/ats.json -o output.json
        """,
    )
    parser.add_argument(
        "-i", "--inputs",
        nargs="+",
        metavar="FILE",
        required=False,
        default=[],
        help="One or more input files (.json, .csv, .pdf, .docx, .txt)",
    )
    parser.add_argument(
        "-c", "--config",
        metavar="CONFIG_FILE",
        help="Path to a JSON projection config file",
    )
    parser.add_argument(
        "--github",
        metavar="GITHUB_URL_OR_USERNAME",
        help="GitHub profile URL or username to include as a source",
    )
    parser.add_argument(
        "-o", "--output",
        metavar="OUTPUT_FILE",
        help="Write JSON output to this file (default: stdout)",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        default=True,
        help="Pretty-print the JSON output (default: true)",
    )

    args = parser.parse_args()

    if not args.inputs and not args.github:
        parser.print_help()
        sys.exit(1)

    # Load config
    config = None
    if args.config:
        config_path = Path(args.config)
        if not config_path.exists():
            print(f"[ERROR] Config file not found: {args.config}", file=sys.stderr)
            sys.exit(1)
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            print(f"[ERROR] Invalid config JSON: {e}", file=sys.stderr)
            sys.exit(1)

    # Run pipeline
    try:
        result = run_pipeline(
            file_paths=args.inputs,
            github_url=args.github,
            config=config,
        )
    except ValueError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)

    # Output
    indent = 2 if args.pretty else None
    json_output = json.dumps(result, indent=indent, ensure_ascii=False, default=str)

    if args.output:
        Path(args.output).write_text(json_output, encoding="utf-8")
        print(f"[INFO] Output written to: {args.output}", file=sys.stderr)
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(json_output)


if __name__ == "__main__":
    main()
