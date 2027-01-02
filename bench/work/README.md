# Sixteen programs, written before Fang was tuned for them

`PLAN.md` says what they do and was written before the first of them; every one is reported. `expect/` holds the output that all languages must give.

    FANG=path/to/fang BLOOD=path/to/blood systemd-run --user --scope -p MemoryMax=3G ./run.py run 7 [name,name]
    ./run.py build 3        # optimized build times, each from nothing
    ./run.py lines          # lines without blank ones and comments
    ./run.py table          # results.json as Markdown

Wall time, processor time and peak memory are each the best of all rounds. The order of the languages changes in each round. `launch.c` starts the programs, since the
peak memory of a child begins with that of whoever started it. `fang-4k` is the same Fang program with `FANG_HUGE=0`.

- Rust is built as in `bench/run.py`, and stripped. C has `-ffp-contract=off`, or its last digits would differ. Blood keeps its own default, x86-64-v3; the others use `-march=native`.
- Fang and Blood stop at an overflow and a wrong index, Rust in release only at a wrong index, C at neither.
- Strings are views into the text in `json` in all languages. `strsort` uses the sort of each library (C: `qsort` with `strcmp`); `text` uses `replace` of the library (C: `memmem`).
- `vm.c` does not free its syntax tree. Sanitizers (address, undefined) find nothing else in the C versions.
- `why/` holds the variants used to find reasons (`why/why.py`), `awkward/` small programs for what was hard to write. Neither counts in the results.
- `tool/` has the scripts used here. `bench.sh` and `one.sh` hold paths of the machine they were written on; put a compiler at `tool/fang` or set `FANG`. `report.py` joins the two passes.
- `REPORT-1.1.0.md` has the first results and the reasons, `REPORT-1.2.0.md` and `REPORT-1.3.0.md` what became of them, `why/generated.md` the C behind them.
