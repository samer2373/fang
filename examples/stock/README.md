# Stock

Stock and orders of a small shop. It runs on your own computer, is used in the browser, and keeps everything in one file.

![Today](../../docs/images/stock.png)

```
fang run main.fang --demo          # an example shop to look around in; nothing is saved
fang run main.fang                  # http://127.0.0.1:8090, data in data/stock.db
fang build --release main.fang -o stock     # one program; the page and the fonts are inside
./stock --port 9000 --data ~/shop
./stock --check                     # adds everything up again (while the app is closed)
./stock --forget-people             # nobody has to log in any more, for when an owner forgot the password
```

**What it does**

- An order holds its goods at once, so nothing is sold twice. They leave the shelf when the order is marked as sent, and come back when it is returned.
- A barcode scanner works everywhere in the app, without any setting: in a new order it adds the product, while goods are counted it counts, elsewhere it
  opens the product, and an unknown code starts a new one. (Scanners that act as a keyboard and end with Enter, which is how they come.)
- Every change of the shelf is in the history: deliveries, sales, returns, losses, counts.
- *Today* shows what has to be done: orders to send, products to reorder, money to come.
- Products are read from a CSV file and written to one, also orders and the history. A file with one mistake changes nothing, and the message names the line.
- Money is counted in cents, never in fractions; currencies without cents and with three decimals work, too.

- Invoices have numbers without gaps, show the tax that is in the prices, and never change, whatever happens to the shop or the order later. If an invoiced
  order is cancelled or comes back, a credit note is made for it. Print one, or save it as a PDF from the browser.
- People: as long as nobody is on the list, nobody has to log in. Afterwards every order and every change of the shelf says who did it, and only owners
  change products, prices, the shop and the list.

**What it does not do**: reading barcodes with a camera, printing labels, several taxes at once, several shelves, returning a part of an order. What an invoice must say differs between countries: ask somebody who
knows before you rely on it. It answers only this computer. The logins keep people apart who work in the app; whoever can read the files of this computer can read the data.

A copy of `data/stock.db` is a backup.

## How it is made

| | |
|---|---|
| `shop.fang` | the shop: products, orders, the history. It knows nothing about web pages |
| `people.fang` | who may use it: passwords, logins, owners |
| `main.fang` | the server |
| `demo.fang` | the example shop |
| `page.html` `app.css` `app.js` | the page, without any library |

An order touches several things: the products, the order, two lists, the history. They are saved as one batch of `std/store`, all or nothing, also when the
computer goes off in the middle. The server refuses requests that another web page could make: a wrong `Host`, or anything but JSON.

`python3 test.py fang` compares thousands of random changes with a model of the shop in Python, kills the program again and again, and looks whether everything is still there.
With 5,000 products and 30,000 orders (on an i7-11800H), a page of orders takes 0.4 ms, a search through all of them 29 ms, the overview 65 ms, and starting 60 ms.
