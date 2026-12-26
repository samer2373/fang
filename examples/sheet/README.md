# sheet

A spreadsheet for the desktop: formulas, charts, undo, files, copy and paste with other programs. One source for Linux, Windows, macOS and
the browser, 2,500 lines of Fang, one file of about 400 KB, nothing to install.

![A budget with a chart](../../docs/images/sheet.png)

```
fang build --release main.fang -o sheet && ./sheet budget.sheet
./sheet numbers.csv                          # .csv opens too
./sheet in.csv --to out.csv                  # compute without a window
./sheet budget.sheet --shot out.png F1:F13   # a picture, with a chart of these cells
```

- **Formulas**: `+ - * / ^ & %`, comparisons, areas, `$` for cells that stay when copied, and 44 functions: `SUM AVERAGE MIN MAX COUNT
  COUNTA COUNTIF SUMIF PRODUCT MEDIAN STDEV IF IFERROR AND OR NOT ROUND ABS INT MOD SQRT POWER EXP LN LOG10 PI SIN COS TAN LEN LEFT
  RIGHT MID UPPER LOWER TRIM CONCAT REPT FIND VLOOKUP INDEX MATCH ROW COLUMN`. While you type one, click or pull over cells to put them in.
- **Editing**: type to replace, F2 or a double click to change. Pull the small square to go on with a row of numbers or formulas. Ctrl
  with C X V Z Y S O F (find) G (go to) B (bold) D (fill down) A, arrows and Home/End. Pull the edge of a column to make it wider, double
  click it to fit.
- **Tables**: rows and columns come and go and formulas follow; sort by the column with the cursor; Chart draws what is selected.
- Closing the window keeps your work: a `.sheet` file is saved, anything else goes to a file ending in `.recovered.sheet`.

## How it works

`formula.fang` turns a formula into a short program for a stack. `book.fang` puts all formulas in an order in which each comes after what it
needs, and after a change computes only those that depend on it, stopping where a result stays the same. A circle is found and named, not
followed. Every change, also of a thousand cells, is one step of undo. `main.fang` is the window and `chart.fang` the charts.

## Numbers

i7-11800H, release build. Two formulas for each of 100,000 rows and one sum over all:

| | |
|---|---|
| typing 300,000 cells into the book | 74 ms |
| computing 200,001 formulas | 40 ms |
| changing one cell and computing what depends on it | 11 ms |
| `big.csv --to out.csv`, everything from reading to writing | 0.43 s |

`python3 test.py ../../fang` makes random sheets and compares every cell with Python: 20,370 cells of 150 sheets agree. That checks
arithmetic, comparisons, errors and 16 of the functions; the others have a few tests or none.

## What is missing

Excel files, dates, more than one sheet in a book, merged cells, fonts and borders, printing, file dialogs (Open and Save ask for a path),
and right-to-left text. In the browser files last until the page closes.
