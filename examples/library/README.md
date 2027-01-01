# A Fang library for Python, C and JavaScript

[fast.fang](fast.fang) has a few functions that are slow in Python: how far two words are apart, which of many words is nearest,
smoothing a long row of numbers. `export` in front of `fn` is all that makes them callable from outside.

```
fang build --lib fast.fang -o fast                  # libfast.so (.dylib, fast.dll), fast.h and fast.py
fang build --lib --target wasm fast.fang -o fast    # fast.wasm and fast.js
```

```python
import array, fast

fast.nearest("informashun", "formation\ninformation\nhouse")   # 1
xs = array.array("d", [0, 10, 10, 10])
fast.smooth(xs, 0.5)                                           # in place, without a copy; NumPy arrays work the same
fast.smooth(xs, 2)                                             # FangError: ...: precondition failed; Python goes on
```

```js
import { nearest } from './fast.js';     // Node and the browser, see index.html
nearest('informashun', 'formation\ninformation\nhouse');       // 1
```

```c
#include "fast.h"                        /* cc main.c -L. -lfast -Wl,-rpath,. */
int64_t steps;
if (fast_distance("kitten", 6, "sitting", 7, &steps)) puts(fast_error());
```

## Is it worth it?

`python3 bench.py` and `node bench.mjs`, on an 11th Gen Core i7-11800H with Python 3.14, NumPy 2.6 and Node 26; the best of several rounds,
while other programs were using the computer:

| from Python | Python | NumPy | Fang |
| --- | ---: | ---: | ---: |
| the nearest of 20,000 words, one call | 198 ms | | 0.9 ms |
| the same, a call for each word | 198 ms | | 36 ms |
| smooth 1,000,000 numbers | 59 ms | | 2.9 ms |
| average and deviation of 1,000,000 numbers in an array | 67 ms | 2.2 ms | 5.5 ms |
| the same from a list, which has to be copied | 67 ms | | 20 ms |
| `add(1, 2)` | 36 ns | | 1100 ns |
| a function that does nothing | 32 ns | | 190 ns |

| from JavaScript | JavaScript | Fang |
| --- | ---: | ---: |
| the nearest of 20,000 words, one call | 21 ms | 5.3 ms |
| smooth 1,000,000 numbers | 3.3 ms | 4.5 ms |
| `add(1, 2)` | | 180 ns |
| a function that does nothing | | 27 ns |

So: give a library much to do in one call. From Python the way there and back costs about a microsecond, most of it in `ctypes`, and a tiny
function is faster in Python itself. What NumPy has a function for, NumPy does faster; Fang is for what it has none for. JavaScript is quick by itself, and numbers are
copied into the library's memory and back: for a simple loop like `smooth` that costs more than it gains. The nearest word uses all
processors from Python and C, and one from JavaScript.
