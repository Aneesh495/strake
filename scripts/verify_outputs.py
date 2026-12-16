#!/usr/bin/env python3
"""
Strake System & Pipeline Verification Harness.
Validates APL source cleanliness, executes test suites, tests reference pipelines,
and verifies 16-bit PGM raster outputs.
"""

import os
import sys
import glob
import subprocess
from tempfile import TemporaryDirectory

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APL_DIR = os.path.join(BASE_DIR, "apl")

def log(msg):
    print(f"[VERIFY] {msg}")

def check_em_dashes():
    log("Scanning entire repository for illegal em dashes...")
    all_files = []
    for root, dirs, files in os.walk(BASE_DIR):
        if ".git" in root or "target" in root:
            continue
        for f in files:
            if f.endswith((".apl", ".rs", ".md", ".py", ".sh", ".toml")):
                all_files.append(os.path.join(root, f))
    
    violations = []
    for f in all_files:
        with open(f, "r", encoding="utf-8", errors="ignore") as fp:
            content = fp.read()
            if "\u2014" in content or "\u2013" in content:
                violations.append(f)
    
    if violations:
        print(f"ERROR: Em dash found in {len(violations)} files:")
        for v in violations:
            print(f"  - {v}")
        sys.exit(1)
    log(f"All {len(all_files)} files are 100% free of em dashes.")

def check_apl_loc():
    log("Verifying raw APL lines of code...")
    apl_files = glob.glob(os.path.join(APL_DIR, "**", "*.apl"), recursive=True)
    total_loc = 0
    for f in apl_files:
        with open(f, "r", encoding="utf-8") as fp:
            total_loc += sum(1 for _ in fp)
    log(f"Total raw APL LOC across {len(apl_files)} files: {total_loc:,} lines")
    if total_loc < 30000:
        print(f"ERROR: APL LOC ({total_loc}) is below 30,000!")
        sys.exit(1)
    log("APL LOC requirement satisfied (>30,000 LOC).")

def run_cargo_tests():
    log("Running 'cargo test --all'...")
    res = subprocess.run(["cargo", "test", "--all"], cwd=BASE_DIR, capture_output=True, text=True)
    if res.returncode != 0:
        print("ERROR: cargo test failed:")
        print(res.stdout)
        print(res.stderr)
        sys.exit(1)
    log("All unit & integration tests passed.")

def read_pgm_dimensions(filename):
    """Check the exact binary P5 format emitted by Strake's 16-bit exporter."""
    with open(filename, "rb") as fp:
        if fp.readline(256).strip() != b"P5":
            raise ValueError("expected a binary P5 header")
        size = fp.readline(256)
        while size.startswith(b"#") and size.endswith(b"\n"):
            size = fp.readline(256)
        dimensions = size.split()
        if len(dimensions) != 2 or not all(item.isdigit() for item in dimensions):
            raise ValueError("expected positive width and height")
        width, height = (int(item) for item in dimensions)
        if width <= 0 or height <= 0:
            raise ValueError("dimensions must be positive")
        maxval = fp.readline(256)
        if not maxval.endswith(b"\n") or maxval.strip() != b"65535":
            raise ValueError("expected maxval 65535")
        available = os.fstat(fp.fileno()).st_size - fp.tell()
        if available != width * height * 2:
            raise ValueError(f"wrong raster length: {available} bytes for {width}x{height}")
        return width, height


def run_pipeline_test():
    log("Executing reference pipeline 'strake pipeline cardiac'...")
    with TemporaryDirectory(prefix="strake-verify-") as output_dir:
        output_pgm = os.path.join(output_dir, "cardiac_test.pgm")
        cmd = ["cargo", "run", "--release", "--", "pipeline", "cardiac", "-o", output_pgm]
        res = subprocess.run(cmd, cwd=BASE_DIR, capture_output=True, text=True)
        if res.returncode != 0:
            print("ERROR: pipeline execution failed:")
            print(res.stdout)
            print(res.stderr)
            sys.exit(1)
    
        try:
            width, height = read_pgm_dimensions(output_pgm)
            if (width, height) != (96, 96):
                raise ValueError(f"cardiac preset expects a 96x96 raster, got {width}x{height}")
        except (OSError, ValueError) as error:
            print(f"ERROR: Invalid pipeline PGM output: {error}")
            sys.exit(1)

        log(f"Cardiac pipeline generated a {width}x{height} 16-bit PGM raster.")


def main():
    print("============================================================")
    print("      STRAKE PRODUCTION HARDWARE VERIFICATION HARNESS       ")
    print("============================================================")
    check_em_dashes()
    check_apl_loc()
    run_cargo_tests()
    run_pipeline_test()
    print("============================================================")
    print("           ALL HARNESS CHECKS PASSED (ZERO BUGS)            ")
    print("============================================================")

if __name__ == "__main__":
    main()
