# Stock

Stock and orders of a small shop. It runs on your own computer, is used in the browser, and keeps everything in one file.

![Today](../../docs/images/stock.png)

```
fang run main.fang --demo          # an example shop to look around in; nothing is saved
fang run main.fang                  # http://127.0.0.1:8090, data in data/stock.db
fang build --release main.fang -o stock     # one program; the page and the fonts are inside
./stock --port 9000 --data ~/shop
./stock --check                     # adds everything up again (while the app is closed)
```

**What it does**

- An order holds its goods at once, so nothing is sold twice. They leave the shelf when the order is marked as sent, and come back when it is returned.
- Every change of the shelf is in the history: deliveries, sales, returns, losses, counts.
- *Today* shows what has to be done: orders to send, products to reorder, money to come.
- Products are read from a CSV file and written to one, also orders and the history. A file with one mistake changes nothing, and the message names the line.
- Money is counted in cents, never in fractions; currencies without cents and with three decimals work, too.

**What it does not do**: taxes, invoices, several shelves, returning a part of an order, and several people with their own logins. It answers only this
computer; whoever can use this computer can use it.

A copy of `data/stock.db` is a backup.

## How it is made

| | |
|---|---|
| `shop.fang` | the shop: products, orders, the history. It knows nothing about web pages |
| `main.fang` | the server and who may ask it |
| `demo.fang` | the example shop |
| `page.html` `app.css` `app.js` | the page, without any library |

An order touches several things: the products, the order, two lists, the history. They are saved as one batch of `std/store`, all or nothing, also when the
computer goes off in the middle. There is no login, so the server refuses requests that another web page could make: a wrong `Host`, or anything but JSON.

`python3 test.py fang` compares thousands of random changes with a model of the shop in Python, kills the program again and again, and looks whether everything is still there.
With 5,000 products and 30,000 orders (on an i7-11800H), a page of orders takes 0.4 ms, a search through all of them 29 ms, the overview 65 ms, and starting 60 ms.
