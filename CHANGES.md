# Changes that may concern your programs

## 0.3.0

Programs that compiled with 0.2.0 may be refused now. Each error says what to write instead.

**Means something else now**

- `[1, 2]` and `[0; n]` are lists, and so values, everywhere. Until now they were a slice unless the compiler saw them grow, and then `var b = a` could share
  its elements with `a`: writing to `b[0]` changed `a[0]`. In `[[0; w]; h]`, all rows were the same row. Both were mistakes. Where a type asks for a slice
  (`let xs: []i64 = [1, 2]`), it is still one.

**Refused now**

- `let xs = [3, 1, 2]` and then `xs[0] = 1` or `sort(xs)`: declare it with `var`.
- `sort(xs)` for a list: `sort(mut xs)`, as for every other function that changes what it gets.
- `f(mut xs, xs[1..])`: the function would look into a list that it is changing. Pass `xs[1..].to_list()`.
- A `Result` that nobody looks at, and `write_file(...)`, `db.put(...)` and the like whose `false` nobody looks at. If it does not matter: `let _ = ...`.
- An enum field that is neither given nor has a default. It used to be the first variant, silently.
- A contract (`requires`, `ensures`) that prints, writes files or changes its arguments, and a call that can never fulfil `requires`.
- Unknown names in a generic function that nobody calls; generic functions that call themselves with ever larger types; reading `_`.
- A zero byte inside a constant text that goes to a C function.

**New**

- Defaults for fields: `struct Account { name: str, level: Level = .User }`, also used by `read_json` for what a text does not have.
- Fields and functions whose names begin with `__` can be used in the file that declares them, and nowhere else.
- `fang build --locked` refuses packages that are not exactly what `fang.pkgs` says.
- `fang profile --memory` says who makes the memory grow.
- A warning (`twice`) where a request changes a store and then calls `req.work`, which handles the request again from the top.
- An error inside a generic function says which call, with which types, led there.
- `par for` uses all processor cores in the browser, too (`--target web`), if the page is sent with two headers; see "Other systems" in the guide.
- What a program had printed is no longer lost if it stops inside a `par for`.
- `std/growing`: text that grows and is handed out in between without a copy.
