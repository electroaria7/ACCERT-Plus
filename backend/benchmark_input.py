"""Compare indexed selection with the original algorithm on identical accounts."""
import argparse
import json
import statistics
import subprocess
import time
import types
from pathlib import Path
from backend.common.analysis import HierarchyBuilder


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", default="dcaa9ed")
    parser.add_argument("--rows", type=int, nargs="+", default=[1000, 5000])
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output")
    args = parser.parse_args()
    if args.repeats < 1 or any(n < 1 or n > 10_000 for n in args.rows):
        parser.error("Use positive repeats and row counts no greater than 10,000 for the quadratic baseline")
    root = Path(__file__).resolve().parents[1]
    source = subprocess.run(["git", "show", args.baseline+":backend/common/core.py"], cwd=root,
                            check=True, capture_output=True, text=True, encoding="utf-8").stdout
    original = types.ModuleType("baseline_core")
    exec(compile(source, "baseline_core.py", "exec"), original.__dict__)
    samples = []
    for count in args.rows:
        rows = [{"Account No.":str(900000+i),"Materials":1,"Labor":0,"Total":1} for i in range(count)]
        timings = {}
        for name, function in [("baseline",original.HierarchyBuilder.get_leaf_accounts),("indexed",HierarchyBuilder.get_leaf_accounts)]:
            runs = []
            for _ in range(args.repeats):
                start = time.perf_counter(); selected = function(rows); runs.append(time.perf_counter()-start)
                assert len(selected) == count
            timings[name] = statistics.median(runs)
        samples.append({"rows":count, "median_seconds":timings,
                        "speedup":timings["baseline"]/timings["indexed"]})
    report = {"baseline_commit":args.baseline,"repeats":args.repeats,"samples":samples,
              "method":"Median domain-only leaf selection on identical distinct equal-length accounts; not a full upload/load benchmark"}
    if args.output:
        Path(args.output).write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    main()
