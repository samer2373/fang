"use strict";
// ---------- small helpers ----------
const $ = id => document.getElementById(id), main = $("main"), dialog = $("dialog");
const SVG = "http://www.w3.org/2000/svg";
// Builds elements. Text only ever becomes text, so a product called "<b>" is shown as that.
function put(e, attrs, kids) {
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === false || v === null) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "value") e.value = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(3)) if (c !== undefined && c !== null && c !== false) e.append(c);
  return e;
}
const h = (tag, attrs, ...kids) => put(document.createElement(tag), attrs, kids);
const s = (tag, attrs, ...kids) => put(document.createElementNS(SVG, tag), attrs, kids);
const many = (n, one, more) => `${n.toLocaleString()} ${n === 1 ? one : more || one + "s"}`;

let all = null;                                  // what the server last said
let draft = null;                                // the order that is being written
let timer = 0;
function say(text, bad) {
  clearTimeout(timer);
  $("note").textContent = text; $("note").className = bad ? "bad" : ""; $("note").hidden = false;
  timer = setTimeout(() => $("note").hidden = true, bad ? 8000 : 3500);
}
async function ask(path, body) {
  let r;
  try {
    r = await fetch(path, body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  } catch { throw new Error("The program does not answer. Start it again, then reload this page."); }
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 && path !== "/api/login") { all = null; showLogin(); throw new Away(); }
  if (!r.ok) throw new Error(cap(d.error || `The program answered ${r.status}.`));
  return d;
}
const cap = t => t.charAt(0).toUpperCase() + t.slice(1) + (/[.?!]$/.test(t) ? "" : ".");
class Away extends Error { constructor() { super("Log in first."); } }     // the log-in page is shown already
const owner = () => all.me.owner;
async function load() {
  all = await ask("/api/all");
  all.by = new Map(all.products.map(p => [p.id, p]));
  $("shop").textContent = $("phone-shop").textContent = all.settings.shop || "Stock";
  $("n-open").textContent = all.open.length || "";
  $("n-low").textContent = low().length ? `${low().length} low` : "";
  $("side").hidden = false; $("menu").hidden = false;
  $("me").hidden = !all.guarded; $("me-name").textContent = all.me.name;
  $("where").textContent = all.demo ? "An example shop. Nothing you do here is saved." : "Saved on this computer only.";
}
// A button that changes something: once at a time, then everything is read again.
function act(path, body, done) {
  return async e => {
    const b = e.currentTarget; b.disabled = true;
    try { const r = await ask(path, body); await load(); say(done(r)); await show(true); }
    catch (x) { if (!(x instanceof Away)) say(x.message, true); b.disabled = false; }
  };
}

// ---------- how things are written ----------
const unit = () => 10 ** all.digits;
const moneyIn = (n, currency, digits) => new Intl.NumberFormat(undefined, {style: "currency", currency, minimumFractionDigits: digits, maximumFractionDigits: digits}).format(n / 10 ** digits);
const money = n => moneyIn(n, all.settings.currency, all.digits);
const plainMoney = n => (n / unit()).toFixed(all.digits);
const date = t => new Intl.DateTimeFormat(undefined, {day: "numeric", month: "short", year: "numeric"}).format(t * 1000);
const moment = t => new Intl.DateTimeFormat(undefined, {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"}).format(t * 1000);
const dayOf = t => { const d = new Date(t * 1000); return Math.round(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 864e5); };
function ago(t) { const n = dayOf(all.now) - dayOf(t); return n <= 0 ? "today" : n === 1 ? "yesterday" : `${n} days ago`; }
const free = p => p.stock - p.held;
const isLow = p => !p.archived && (free(p) < p.low || free(p) === p.low && p.low > 0 || free(p) < 0);
const low = () => all.products.filter(isLow).sort((a, b) => free(a) / (a.low || 1) - free(b) / (b.low || 1));
const goods = o => o.lines.map(l => `${l.qty} × ${l.name}`).join(", ");
const pieces = o => o.lines.reduce((n, l) => n + l.qty, 0);
const STATE = {Open: ["To send", "warn"], Sent: ["Sent", ""], Cancelled: ["Cancelled", ""], Returned: ["Returned", ""]};
const pill = (t, kind) => h("span", {class: `pill ${kind || ""}`}, t);
const states = o => [pill(...STATE[o.state]), (o.state === "Open" || o.state === "Sent") && pill(o.paid ? "Paid" : "Not paid", o.paid ? "pos" : "warn")];

function shelf(p) {
  const top = Math.max(p.stock, p.low * 2, 1), w = n => Math.max(0, n) / top * 100, f = Math.max(0, free(p));
  return s("svg", {class: "shelf", viewBox: "0 0 100 12", preserveAspectRatio: "none", role: "img", "aria-label": `${free(p)} free, ${p.held} held for orders, reorder at ${p.low}`},
    s("rect", {class: "all", y: 2, width: 100, height: 8}),
    s("rect", {class: "held", y: 2, x: w(f), width: w(Math.min(p.held, p.stock)), height: 8}),
    s("rect", {class: `free${isLow(p) ? " low" : ""}`, y: 2, width: w(f), height: 8}),
    p.low > 0 && s("line", {class: "mark", x1: w(p.low), x2: w(p.low), y1: 0, y2: 12, "vector-effect": "non-scaling-stroke"}));
}
const legend = () => h("div", {class: "legend"}, h("span", {class: "free"}, "Free to sell"), h("span", {class: "low"}, "Free, but time to reorder"), h("span", {class: "held"}, "Held for orders"), h("span", {class: "mark"}, "Reorder here"));
const title = (text, sub, ...actions) => h("div", {class: "title-row"}, h("div", {}, h("h1", {}, text), sub && h("p", {class: "sub"}, sub)), actions.length > 0 && h("div", {class: "actions"}, actions));
const panel = (name, right, ...kids) => h("section", {class: "panel"}, h("header", {}, h("h2", {}, name), right && h("span", {class: "meta"}, right)), kids);
const empty = (...t) => h("p", {class: "empty"}, t);

// ---------- today ----------
function chart(days) {
  const W = 760, H = 190, L = 46, B = 22, T = 8, high = Math.max(...days.map(d => d.sum), unit());
  let step = 10 ** Math.floor(Math.log10(high / 4)); step = Math.max(1, step * [1, 2, 2.5, 5, 10].find(x => step * x * 4 >= high));
  const top = Math.ceil(high / step) * step, y = v => T + (H - T - B) * (1 - v / top), bw = (W - L) / days.length;
  const short = v => new Intl.NumberFormat(undefined, {notation: "compact", maximumFractionDigits: 1}).format(v / unit());
  const at = d => new Date(d.day + "T12:00:00"), label = d => new Intl.DateTimeFormat(undefined, {day: "numeric", month: "short"}).format(at(d));
  const tip = h("div", {class: "tip", hidden: true}), box = h("div", {class: "chart"});
  const on = (d, i) => () => {
    tip.replaceChildren(label(d), h("br"), `${money(d.sum)}, ${many(d.orders, "order")}`); tip.hidden = false;
    const w = box.clientWidth, x = (L + bw * (i + .5)) / W * w, half = tip.offsetWidth / 2;
    tip.style.left = `${Math.min(w - half, Math.max(half, x))}px`; tip.style.top = `${y(d.sum) - 6}px`;
  };
  const off = () => tip.hidden = true, lines = [];
  for (let v = 0; v <= top; v += step) lines.push(v);
  const draw = s("svg", {viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: "none", role: "img", "aria-label": `Sales of each of the last ${days.length} days, the highest ${money(high)}`});
  put(draw, {}, lines.map(v => s("line", {class: "grid", x1: L, x2: W, y1: y(v), y2: y(v), "vector-effect": "non-scaling-stroke"})));
  put(draw, {}, days.map((d, i) => s("g", {onmouseenter: on(d, i), onmouseleave: off}, s("rect", {class: "hit", x: L + bw * i, y: T, width: bw, height: H - T - B}),
    d.sum > 0 && s("rect", {class: "bar1", x: L + bw * i + bw * .16, y: y(d.sum), width: bw * .68, height: y(0) - y(d.sum)}))));
  // the words stand beside the drawing, so they keep their shape however wide it is
  const words = lines.map(v => { const e = h("span", {class: "meta tick"}, short(v)); e.style.cssText = `position:absolute;left:0;top:${y(v) - 8}px;line-height:16px`; return e; });
  for (let i = 0; i < days.length; i += 7) {
    const e = h("span", {class: "meta"}, label(days[days.length - 1 - i]));
    const x = (L + bw * (days.length - i - .5)) / W * 100;
    e.style.cssText = i ? `position:absolute;left:${x}%;top:${H - 18}px;transform:translateX(-50%)` : `position:absolute;right:0;top:${H - 18}px`;
    words.push(e);
  }
  return put(box, {}, [draw, words, tip]);
}
function today() {
  if (all.first) return start();
  const l = low(), late = all.open.filter(o => dayOf(all.now) - dayOf(o.created) >= 2), due = all.unpaid.reduce((n, o) => n + o.sum, 0);
  const total = all.sales.days.reduce((n, d) => n + d.sum, 0), count = all.sales.days.reduce((n, d) => n + d.orders, 0);
  const line = (all.open.length ? `${many(all.open.length, "order waits", "orders wait")} to be sent` : "No order waits to be sent") + (l.length ? `, and ${many(l.length, "product is", "products are")} due for reordering.` : ", and the shelf is full enough.");
  if (!all.products.length) return [title("Today", "The shop is ready. Its products come first."), empty("No products yet. ", h("a", {href: "#products"}, "Add the first one or read them from a file"), ".")];
  return [title("Today", line, h("a", {class: "btn primary", href: "#new"}, "New order")),
    h("div", {class: "two"},
      h("div", {class: "stack"},
        h("div", {class: "orders-today"}, panel("To send", late.length ? h("span", {class: "late"}, `${many(late.length, "has", "have")} waited two days or more`) : "Oldest first",
          all.open.length ? all.open.slice(0, 5).map(o => h("div", {class: "row"},
            h("div", {}, h("a", {class: "name", href: `#orders/${o.id}`}, o.customer), h("div", {class: "sub"}, goods(o)), h("div", {class: "meta"}, `Order ${o.id}, ${ago(o.created)}`, o.note && `. ${o.note}`)),
            h("div", {class: "sum"}, money(o.sum), h("div", {class: "meta"}, o.paid ? "Paid" : "Not paid")),
            h("button", {class: "btn", onclick: act(`/api/orders/${o.id}/send`, {}, () => `Order ${o.id} is sent.`), "aria-label": `Mark order ${o.id} as sent`}, "Mark sent"))) : empty("Everything is sent."),
          all.open.length > 5 && h("a", {class: "more", href: "#orders/open"}, `Show all ${all.open.length}`))),
        panel("Sales, last 30 days", "by day of the order", h("p", {class: "figure"}, money(total)), h("p", {class: "meta"}, many(count, "order"), ", without cancelled and returned ones"), chart(all.sales.days))),
      h("div", {class: "stack"},
        panel("Time to reorder", l.length ? "free to sell, of the level" : "",
          l.length ? l.slice(0, 6).map(p => h("div", {class: "row goods"}, h("div", {}, h("a", {class: "name", href: `#products/${p.id}`}, p.name), h("div", {class: "meta"}, `${many(sold(p), "piece")} sold in 30 days`)), h("div", {}, shelf(p), h("div", {class: "sum"}, `${free(p)} of ${p.low}`)))) : empty("No product is at its reorder level."),
          l.length > 6 && h("a", {class: "more", href: "#products/low"}, `Show all ${l.length}`)),
        panel("Not paid yet", all.unpaid.length ? `${money(due)} in all` : "",
          all.unpaid.length ? all.unpaid.slice(0, 4).map(o => h("div", {class: "row"}, h("div", {}, h("a", {class: "name", href: `#orders/${o.id}`}, o.customer), h("div", {class: "meta"}, `Order ${o.id}, ${ago(o.created)}`)), h("div", {class: "sum"}, money(o.sum)),
            h("button", {class: "btn", onclick: act(`/api/orders/${o.id}/paid`, {paid: true}, () => `Order ${o.id} is paid.`), "aria-label": `Mark order ${o.id} as paid`}, "Mark paid"))) : empty("Every order is paid."),
          all.unpaid.length > 4 && h("a", {class: "more", href: "#orders/unpaid"}, `Show all ${all.unpaid.length}`))))];
}
const sold = p => all.sales.pieces[p.id] || 0;
function start() {
  return [title("Set up your shop", "Everything stays in one file on this computer."), h("div", {class: "panel"}, settingsForm("Open the shop", () => location.hash = "#products"))];
}

// ---------- products ----------
let find = "";
function products(which) {
  const q = find.trim().toLowerCase(), rows = all.products.filter(p => (which === "archive" ? p.archived : which === "low" ? isLow(p) : !p.archived) && (!q || p.name.toLowerCase().includes(q) || p.sku.toLowerCase().includes(q) || p.barcode === barcode(q))).sort((a, b) => a.name.localeCompare(b.name));
  const here = all.products.filter(p => !p.archived), value = here.reduce((n, p) => n + p.stock * p.cost, 0);
  const tab = (id, text) => h("a", {href: id ? `#products/${id}` : "#products", "aria-current": which === id && "page"}, text);
  const table = rows.length ? h("div", {class: "table-wrap"}, h("table", {class: "list"},
    h("thead", {}, h("tr", {}, h("th", {}, "Product"), h("th", {}, "Shelf"), ["Free", "Held", "Reorder at", "Sold, 30 days", "Price"].map(t => h("th", {class: "n"}, t)))),
    h("tbody", {}, rows.map(p => h("tr", {}, h("td", {class: "lead"}, h("a", {href: `#products/${p.id}`}, p.name), p.sku && h("span", {class: "sub code"}, p.sku)), h("td", {class: "w-shelf"}, shelf(p)),
      h("td", {class: "n", "data-is": "Free"}, free(p).toLocaleString()), h("td", {class: "n", "data-is": "Held"}, p.held.toLocaleString()), h("td", {class: "n", "data-is": "Reorder at"}, p.low.toLocaleString()), h("td", {class: "n", "data-is": "Sold"}, sold(p).toLocaleString()), h("td", {class: "n key"}, money(p.price)))))))
    : empty(q ? `No product matches “${find.trim()}”.` : which === "archive" ? "The archive is empty." : which === "low" ? "No product is at its reorder level." : "No products yet. Add the first one, or read a table from a file.");
  return [title("Products", here.length ? `${many(here.length, "product")}, ${money(value)} on the shelf at cost` : "What you sell", owner() && h("button", {class: "btn", onclick: () => $("file").click()}, "Read from a file"), owner() && h("button", {class: "btn primary", onclick: () => productDialog()}, "Add a product")),
    h("input", {type: "file", id: "file", accept: ".csv,text/csv", hidden: true, onchange: readFile}),
    h("nav", {class: "tabs", "aria-label": "Which products"}, tab("", "On sale"), tab("low", `To reorder (${low().length})`), tab("archive", "Archive")),
    h("div", {class: "bar"}, search("Find a name, code or barcode", () => products(which)), legend()), table];
}
// A search field that keeps the cursor while the list below it changes.
function search(text, again) {
  return h("input", {class: "input find", type: "search", placeholder: text, "aria-label": text, value: find, oninput: async e => {
    find = e.target.value; const at = e.target.selectionStart, mine = find, page = await again();
    if (mine !== find) return;
    main.replaceChildren(...page.flat().filter(Boolean)); const i = main.querySelector(".find"); i.focus(); i.setSelectionRange(at, at);
  }});
}
async function readFile(e) {
  const f = e.target.files[0]; e.target.value = ""; if (!f) return;
  if (f.size > 8e6) return say("This file is too large; 8 MB is the most.", true);
  try {
    const text = new TextDecoder("utf-8", {fatal: true}).decode(await f.arrayBuffer());
    const r = await ask("/api/import", {text}); await load(); say(`${many(r.added, "product")} added, ${r.changed} changed.`); show(true);
  } catch (x) { say(x instanceof TypeError ? "This file is not a table in UTF-8. Save it as CSV UTF-8 and try again." : x.message + " Nothing was changed.", true); }
}
async function product(id) {
  const p = all.by.get(id); if (!p) return missing("product");
  const m = await ask(`/api/moves?product=${id}`);
  return [h("a", {class: "back", href: "#products"}, "All products"),
    title(p.name, [p.sku && h("span", {class: "code"}, p.sku), p.barcode && [p.sku && ", ", "barcode ", h("span", {class: "code"}, p.barcode)], p.archived && " In the archive"], owner() && h("button", {class: "btn", onclick: act(`/api/products/${id}/archive`, {archived: !p.archived}, () => p.archived ? "Back on sale." : "Moved to the archive.")}, p.archived ? "Put back on sale" : "Archive"), owner() && h("button", {class: "btn", onclick: () => productDialog(p)}, "Edit"), h("button", {class: "btn primary", onclick: () => stockDialog(p)}, "Change stock")),
    h("div", {class: "stack"},
      h("dl", {class: "facts"}, fact("Free to sell", free(p).toLocaleString()), fact("Held for orders", p.held.toLocaleString()), fact("Price", money(p.price)), fact("Cost", p.cost ? money(p.cost) : "not given")),
      h("div", {class: "panel"}, h("header", {}, h("h2", {}, `${p.stock.toLocaleString()} on the shelf`), legend()), shelf(p), h("p", {class: "meta"}, `Reorder at ${p.low.toLocaleString()}. ${many(sold(p), "piece")} sold in the last 30 days.`)),
      h("div", {}, h("h2", {}, "What happened on the shelf"), moveTable(m, id)))];
}
const fact = (k, v) => h("div", {}, h("dt", {}, k), h("dd", {}, v));

// ---------- the shelf history ----------
function moveTable(m, id) {
  if (!m.rows.length) return empty("Nothing has moved yet.");
  const body = h("tbody"), more = h("button", {class: "btn", hidden: !m.more}, "Show older ones");
  let last = 0;
  const add = rows => { for (const x of rows) { last = x.id; body.append(h("tr", {}, h("td", {}, moment(x.at)), !id && h("td", {class: "lead"}, h("a", {href: `#products/${x.product}`}, x.name)), h("td", {class: id && "lead"}, x.order ? h("a", {href: `#orders/${x.order}`}, x.why) : x.why, x.by && h("span", {class: "sub"}, `by ${x.by}`)), h("td", {class: "n key"}, (x.change > 0 ? "+" : "−") + Math.abs(x.change).toLocaleString()), h("td", {class: "n", "data-is": "left"}, x.left.toLocaleString()))); } };
  add(m.rows);
  more.onclick = async () => { more.disabled = true; try { const n = await ask(`/api/moves?product=${id || 0}&before=${last}`); add(n.rows); more.hidden = !n.more; } catch (x) { say(x.message, true); } more.disabled = false; };
  return [h("div", {class: "table-wrap"}, h("table", {class: "list"}, h("thead", {}, h("tr", {}, h("th", {}, "When"), !id && h("th", {}, "Product"), h("th", {}, "Why"), h("th", {class: "n"}, "Change"), h("th", {class: "n"}, "Left"))), body)), more];
}
const history = async () => [title("Shelf history", "Every delivery, sale, return and count, newest first", h("a", {class: "btn", href: "/history.csv"}, "Save as a table")), moveTable(await ask("/api/moves"), 0)];

// ---------- orders ----------
const SHOWS = {"": "All", open: "To send", sent: "Sent", unpaid: "Not paid", undone: "Cancelled and returned"};
async function orders(which) {
  const get = before => ask(`/api/orders?show=${which || "all"}&find=${encodeURIComponent(find)}&before=${before}`), first = await get(0);
  const body = h("tbody"), more = h("button", {class: "btn", hidden: !first.more}, "Show older ones"); let last = 0;
  const add = rows => { for (const o of rows) { last = o.id; body.append(h("tr", {}, h("td", {class: "code"}, o.id), h("td", {class: "lead"}, h("a", {href: `#orders/${o.id}`}, o.customer), h("span", {class: "sub"}, goods(o))), h("td", {}, date(o.created)), h("td", {}, states(o)), h("td", {class: "n key"}, money(o.sum)))); } };
  add(first.rows);
  more.onclick = async () => { more.disabled = true; try { const n = await get(last); add(n.rows); more.hidden = !n.more; } catch (x) { say(x.message, true); } more.disabled = false; };
  return [title("Orders", `${many(all.open.length, "order")} to send, ${all.unpaid.length} not paid`, h("a", {class: "btn", href: "/orders.csv"}, "Save as a table"), h("a", {class: "btn primary", href: "#new"}, "New order")),
    h("nav", {class: "tabs", "aria-label": "Which orders"}, Object.entries(SHOWS).map(([id, t]) => h("a", {href: id ? `#orders/${id}` : "#orders", "aria-current": which === id && "page"}, t))),
    h("div", {class: "bar"}, search("Find a customer, number or product", () => orders(which))),
    first.rows.length ? h("div", {class: "table-wrap"}, h("table", {class: "list"}, h("thead", {}, h("tr", {}, h("th", {}, "Order"), h("th", {}, "Customer"), h("th", {}, "Date"), h("th", {}, "How it stands"), h("th", {class: "n"}, "Sum"))), body)) : empty(find.trim() ? `No order matches “${find.trim()}”.` : which ? "No such orders." : "No orders yet."), more];
}
async function order(id) {
  const o = (await ask(`/api/orders?find=%23${id}&before=${id + 1}`)).rows.find(o => o.id === id); if (!o) return missing("order");
  const b = (text, doing, done, kind) => h("button", {class: `btn ${kind || ""}`, onclick: act(`/api/orders/${id}/${doing}`, {}, () => done)}, text), live = o.state === "Open" || o.state === "Sent";
  return [h("a", {class: "back", href: "#orders"}, "All orders"),
    h("p", {class: "only-print"}, all.settings.shop),
    title(`Order ${id}, ${o.customer}`, `${date(o.created)}, ${many(pieces(o), "piece")}${o.by ? `, taken by ${o.by}` : ""}`,
      o.state === "Open" && b("Cancel the order", "cancel", "Cancelled; the goods are free again.", "danger"), o.state === "Sent" && b("It came back", "return", "Returned; the goods are on the shelf again."),
      h("button", {class: "btn", onclick: () => print()}, "Print"),
      o.invoice ? h("a", {class: "btn", href: `#invoices/${o.invoice}`}, `Invoice ${o.invoice}`) : live && h("button", {class: "btn", onclick: () => invoiceDialog(o)}, "Make an invoice"),
      o.credit > 0 && h("a", {class: "btn", href: `#invoices/${o.credit}`}, `Credit note ${o.credit}`),
      live && h("button", {class: "btn", onclick: act(`/api/orders/${id}/paid`, {paid: !o.paid}, () => o.paid ? "Marked as not paid." : "Marked as paid.")}, o.paid ? "Not paid after all" : "Mark as paid"), o.state === "Open" && b("Mark as sent", "send", `Order ${id} is sent.`, "primary")),
    h("p", {class: "no-print"}, states(o), " ", h("span", {class: "meta"}, `since ${moment(o.changed)}`)), o.note && h("p", {}, o.note),
    h("div", {class: "table-wrap"}, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Product"), ["Pieces", "Price", "Sum"].map(t => h("th", {class: "n"}, t)))),
      h("tbody", {}, o.lines.map(l => h("tr", {}, h("td", {}, h("a", {href: `#products/${l.product}`}, l.name), l.sku && h("span", {class: "sub code"}, l.sku)), h("td", {class: "n"}, l.qty.toLocaleString()), h("td", {class: "n"}, money(l.price)), h("td", {class: "n"}, money(l.price * l.qty))))),
      h("tfoot", {}, h("tr", {}, h("td", {colspan: 3}, "Total"), h("td", {class: "n"}, money(o.sum))))))];
}
// ---------- invoices ----------
function invoiceDialog(o) {
  if (!all.settings.address) return say(owner() ? "An invoice needs the address of the shop: write it under Shop and files." : "An invoice needs the address of the shop, which an owner can add.", true);
  open(form(`Invoice for order ${o.id}`, "Make the invoice", [h("p", {class: "sub"}, `${o.customer}, ${money(o.sum)}. An invoice gets the next number and cannot be changed afterwards; if the order is cancelled or comes back, a credit note is made for it.`),
    area("address", "Address of the customer", "", "May stay empty if your rules allow it.")],
    async f => { const i = await ask(`/api/orders/${o.id}/invoice`, f); await load(); dialog.close(); location.hash = `#invoices/${i.id}`; }, true));
}
const kindOf = i => i.credits ? "Credit note" : "Invoice";
const digitsOf = i => new Intl.NumberFormat("en", {style: "currency", currency: i.currency}).resolvedOptions().maximumFractionDigits;
const linesOf = text => text.split("\n").map(l => h("span", {class: "line"}, l));
async function invoice(id) {
  const i = await ask(`/api/invoice?id=${id}`), m = n => moneyIn(n, i.currency, i.currency === all.settings.currency ? all.digits : digitsOf(i));
  const row = (k, v, strong) => h("tr", {class: strong && "strong"}, h("td", {colspan: 3}, k), h("td", {class: "n"}, v));
  return [h("a", {class: "back", href: "#invoices"}, "All invoices"),
    title(`${kindOf(i)} ${i.id}`, `${date(i.at)}${i.by ? `, made by ${i.by}` : ""}`, h("a", {class: "btn", href: `#orders/${i.order}`}, `Order ${i.order}`), h("button", {class: "btn primary", onclick: () => print()}, "Print or save as PDF")),
    h("article", {class: "invoice"},
      h("div", {class: "ends"}, h("p", {}, h("strong", {}, i.customer), linesOf(i.customer_address)), h("p", {class: "from"}, h("strong", {}, i.shop), linesOf(i.address), i.tax_id && h("span", {class: "line"}, `${i.tax_name} number ${i.tax_id}`))),
      i.credits > 0 && h("p", {}, "This takes back ", h("a", {href: `#invoices/${i.credits}`}, `invoice ${i.credits}`), "."),
      h("div", {class: "table-wrap"}, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Product"), ["Pieces", "Price", "Sum"].map(t => h("th", {class: "n"}, t)))),
        h("tbody", {}, i.lines.map(l => h("tr", {}, h("td", {}, l.name, l.sku && h("span", {class: "sub code"}, l.sku)), h("td", {class: "n"}, l.qty.toLocaleString()), h("td", {class: "n"}, m(l.price)), h("td", {class: "n"}, m(l.price * l.qty))))),
        h("tfoot", {}, i.tax_rate > 0 && row(`Before ${i.tax_name}`, m(i.sum - i.tax)), i.tax_rate > 0 && row(`${i.tax_name} ${(i.tax_rate / 100).toLocaleString()} %`, m(i.tax)), row("Total", m(i.sum), true)))),
      !i.credits && i.pay && h("p", {class: "pay"}, linesOf(i.pay)))];
}
async function invoices() {
  const first = await ask("/api/invoices"), body = h("tbody"), more = h("button", {class: "btn", hidden: !first.more}, "Show older ones"); let last = 0;
  const add = rows => { for (const i of rows) { last = i.id; body.append(h("tr", {}, h("td", {class: "code"}, i.id), h("td", {class: "lead"}, h("a", {href: `#invoices/${i.id}`}, i.customer), h("span", {class: "sub"}, i.credits ? `Takes back invoice ${i.credits}` : `Order ${i.order}`)), h("td", {}, date(i.at)), h("td", {}, pill(kindOf(i), i.credits && "warn")), h("td", {class: "n key"}, moneyIn(i.sum, i.currency, digitsOf(i))))); } };
  add(first.rows);
  more.onclick = async () => { more.disabled = true; try { const n = await ask(`/api/invoices?before=${last}`); add(n.rows); more.hidden = !n.more; } catch (x) { say(x.message, true); } more.disabled = false; };
  return [title("Invoices", "Numbered without gaps, never changed", h("a", {class: "btn", href: "/invoices.csv"}, "Save as a table")),
    first.rows.length ? h("div", {class: "table-wrap"}, h("table", {class: "list"}, h("thead", {}, h("tr", {}, h("th", {}, "Number"), h("th", {}, "Customer"), h("th", {}, "Date"), h("th", {}, "Kind"), h("th", {class: "n"}, "Sum"))), body)) : empty("No invoices yet. Open an order to make one."), more];
}
const missing = what => [title(`There is no such ${what}`), h("a", {class: "btn", href: `#${what}s`}, `All ${what}s`)];

function newOrder() {
  draft ||= {customer: "", note: "", paid: false, lines: []};
  const body = h("tbody"), sum = h("td", {class: "n"}), wrong = h("p", {class: "wrong", role: "alert", hidden: true}), list = h("div", {class: "choices", hidden: true}), table = h("table", {class: "lines"}), nothing = empty("Find the first product above.");
  // only for looking at: what counts is worked out by the program
  const amount = t => { const n = Number(String(t).replace(",", ".")); return Number.isFinite(n) && n >= 0 ? Math.round(n * unit()) : NaN; };
  const total = () => { const n = draft.lines.reduce((n, l) => n + amount(l.price) * Number(l.qty), 0); sum.textContent = Number.isFinite(n) ? money(n) : "—"; };
  const lines = () => {
    nothing.hidden = draft.lines.length > 0; table.hidden = !nothing.hidden;
    body.replaceChildren(...draft.lines.map(l => { const p = all.by.get(l.product); return h("tr", {}, h("td", {}, p.name, h("span", {class: "sub"}, `${free(p).toLocaleString()} free`)),
      h("td", {class: "n"}, h("input", {class: "input n", inputmode: "numeric", value: l.qty, "aria-label": `Pieces of ${p.name}`, oninput: e => { l.qty = e.target.value; total(); }})),
      h("td", {class: "n"}, h("input", {class: "input n", inputmode: "decimal", value: l.price, "aria-label": `Price of ${p.name}`, oninput: e => { l.price = e.target.value; total(); }})),
      h("td", {class: "n"}, h("button", {type: "button", class: "link", "aria-label": `Take ${p.name} off`, onclick: () => { draft.lines.splice(draft.lines.indexOf(l), 1); lines(); }}, "Remove"))); })); total();
  };
  const pick = p => {
    const l = draft.lines.find(l => l.product === p.id); if (l) l.qty = String(Number(l.qty) + 1 || 1); else draft.lines.push({product: p.id, qty: "1", price: plainMoney(p.price)});
    field.value = ""; list.hidden = true; lines(); field.focus();
  };
  toOrder = p => { if (free(p) <= 0) return say(`${p.name}: none left.`, true); pick(p); list.hidden = true; say(`${p.name}: ${draft.lines.find(l => l.product === p.id).qty} in this order.`); };
  const found = () => { const q = field.value.trim().toLowerCase(); return all.products.filter(p => !p.archived && (p.name.toLowerCase().includes(q) || p.sku.toLowerCase().includes(q) || q && p.barcode === barcode(q))).sort((a, b) => a.name.localeCompare(b.name)).slice(0, 7); };
  const offer = () => { const f = found(); list.hidden = false; list.replaceChildren(...(f.length ? f.map(p => h("button", {type: "button", disabled: free(p) <= 0, onclick: () => pick(p)}, h("span", {}, p.name, " ", h("span", {class: "code"}, p.sku)), h("span", {}, free(p) > 0 ? `${free(p)} free` : "none left"))) : [h("p", {}, "No product matches.")])); };
  const field = h("input", {class: "input", id: "pick", type: "search", autocomplete: "off", placeholder: "Name, code or barcode", oninput: offer, onfocus: offer, onkeydown: e => {
    if (e.key === "Enter") { e.preventDefault(); const p = found().find(p => free(p) > 0); if (p && field.value.trim()) pick(p); }
    if (e.key === "Escape") { e.preventDefault(); list.hidden = true; }      // emptying the field, which browsers do, would open it again
    if (e.key === "ArrowDown") { e.preventDefault(); list.querySelector("button:not(:disabled)")?.focus(); }
  }});
  const picker = h("div", {class: "picker", onfocusout: e => { if (!picker.contains(e.relatedTarget)) list.hidden = true; }}, field, list);
  // a click on a choice must not close the list before it counts (some browsers do not focus buttons)
  list.addEventListener("mousedown", e => e.preventDefault());
  put(table, {}, [h("thead", {}, h("tr", {}, h("th", {}, "Product"), h("th", {class: "n"}, "Pieces"), h("th", {class: "n"}, "Price"), h("th", {}))), body, h("tfoot", {}, h("tr", {}, h("td", {colspan: 2}, "Total"), sum, h("td", {})))]);
  const send = async e => {
    e.preventDefault(); const b = e.submitter || e.target.querySelector(".primary"); b.disabled = true; wrong.hidden = true;
    try { const o = await ask("/api/orders", draft); draft = null; await load(); say(`Order ${o.id} is saved.`); location.hash = `#orders/${o.id}`; }
    catch (x) { wrong.textContent = x.message; wrong.hidden = false; b.disabled = false; }
  };
  lines();
  return [title("New order", "The goods are held for it at once, and leave the shelf when it is sent."),
    h("form", {class: "two", onsubmit: send, novalidate: true},
      h("div", {class: "stack"}, h("label", {class: "field"}, h("span", {}, "Add a product"), picker), nothing, table),
      h("div", {class: "panel stack"},
        h("label", {class: "field"}, h("span", {}, "Customer"), h("input", {class: "input", id: "customer", maxlength: 120, autocomplete: "off", value: draft.customer, oninput: e => draft.customer = e.target.value})),
        h("label", {class: "field"}, h("span", {}, "Note"), h("textarea", {class: "input", maxlength: 500, value: draft.note, oninput: e => draft.note = e.target.value})),
        h("label", {class: "check"}, put(h("input", {type: "checkbox", onchange: e => draft.paid = e.target.checked}), {checked: draft.paid}, []), "Paid already"), wrong,
        h("div", {class: "actions"}, h("button", {class: "btn primary"}, "Save the order"), h("button", {type: "button", class: "btn ghost", onclick: () => { draft = null; location.hash = "#orders"; }}, "Discard"))))];
}

// ---------- forms in a dialog ----------
const field = (name, label, value, more) => h("label", {class: `field ${more?.wide ? "wide" : ""}`}, h("span", {}, label), h("input", {class: "input", name, value: value ?? "", autocomplete: "off", inputmode: more?.mode}), more?.hint && h("small", {}, more.hint));
const area = (name, label, value, hint) => h("label", {class: "field wide"}, h("span", {}, label), h("textarea", {class: "input", name, rows: 3, value: value ?? ""}), hint && h("small", {}, hint));
// Shows a form; `send` gets what was typed. Mistakes are said where they were made and nothing typed is lost.
function form(name, button, kids, send, cancel) {
  const wrong = h("p", {class: "wrong", role: "alert", hidden: true});
  return h("form", {novalidate: true, onsubmit: async e => {
    e.preventDefault(); const b = e.target.querySelector(".primary"); b.disabled = true; wrong.hidden = true;
    try { await send(Object.fromEntries(new FormData(e.target))); } catch (x) { if (x instanceof Away) dialog.close(); wrong.textContent = x.message; wrong.hidden = false; }
    b.disabled = false;
  }}, name && h("h2", {}, name), kids, wrong, h("div", {class: "actions"}, cancel && h("button", {type: "button", class: "btn", onclick: () => dialog.close()}, "Not now"), h("button", {class: "btn primary"}, button)));
}
function open(f) { dialog.replaceChildren(f); dialog.showModal(); f.querySelector("input:not([type=radio])")?.focus(); }
function productDialog(p, code) {
  const c = all.settings.currency;
  open(form(p ? "Edit the product" : "Add a product", p ? "Save" : "Add it", h("div", {class: "fields"},
    field("name", "Name", p?.name, {wide: true}), field("sku", "Code", p?.sku, {hint: "Yours or the maker’s, if there is one."}), field("barcode", "Barcode", p?.barcode || code, {hint: "Scan the package, or type it."}), field("low", "Reorder at", p?.low ?? "", {mode: "numeric", hint: "At this many it shows up as due."}),
    field("price", `Price in ${c}`, p && plainMoney(p.price), {mode: "decimal"}), field("cost", `Cost in ${c}`, p && plainMoney(p.cost), {mode: "decimal", hint: "What you pay for one."}), !p && field("stock", "On the shelf now", "", {mode: "numeric"})),
    async f => { const r = await ask(p ? `/api/products/${p.id}` : "/api/products", f); await load(); dialog.close(); say(p ? "Saved." : `${r.name} is on sale.`); show(true); }, true));
}
function stockDialog(p) {
  const kinds = [["Add", "Goods came in"], ["Remove", "Goods are gone: broken, lost, used"], ["Count", "I counted the shelf"]];
  counting = p;
  open(form(p.name, "Save", [h("p", {class: "sub"}, `${p.stock.toLocaleString()} on the shelf, ${p.held.toLocaleString()} of them held for orders.`),
    h("div", {class: "stack"}, h("div", {role: "radiogroup", "aria-label": "What happened"}, kinds.map(([k, t], i) => h("label", {class: "check"}, h("input", {type: "radio", name: "kind", value: k, checked: i === 0}), t))),
      field("amount", "How many", "", {mode: "numeric", hint: "After a count: how many there are now."}), field("note", "Why", "", {hint: "Shown in the history. May stay empty."}))],
    async f => { const r = await ask(`/api/products/${p.id}/stock`, f); await load(); dialog.close(); say(`${r.stock.toLocaleString()} on the shelf now.`); show(true); }, true));
}
const CURRENCIES = "AED AUD BHD BRL CAD CHF CNY CZK DKK EGP EUR GBP HKD HUF IDR ILS INR IQD JOD JPY KRW KWD LBP MAD MXN MYR NOK NZD OMR PHP PKR PLN QAR RON SAR SEK SGD THB TND TRY UAH USD VND ZAR".split(" ");
function settingsForm(button, then) {
  const names = new Intl.DisplayNames(undefined, {type: "currency"}), now = all.settings.currency;
  return form("", button, h("div", {class: "fields"}, field("shop", "Name of the shop", all.settings.shop), h("label", {class: "field"}, h("span", {}, "Currency"), h("select", {class: "input", name: "currency"}, [...new Set([...CURRENCIES, now])].map(c => h("option", {value: c, selected: c === now}, `${c}, ${names.of(c)}`)))),
    !all.first && [area("address", "Address of the shop", all.settings.address, "Printed on invoices, up to six lines."), field("tax_name", "Name of the tax", all.settings.tax_name), field("tax", "Tax in percent", all.settings.tax ? String(all.settings.tax / 100) : "", {mode: "decimal", hint: "Your prices include it. Empty: no tax."}),
      field("tax_id", "Tax number of the shop", all.settings.tax_id, {wide: true}), area("pay", "How to pay", all.settings.pay, "Printed at the end of an invoice: an account, or how many days there are.")]),
    async f => { await ask("/api/settings", f); await load(); say("Saved."); then(); });
}
function shopPage() {
  return [title("Shop and files", all.demo ? "An example shop: nothing here is saved" : "Everything is in one file, data/stock.db; a copy of it is a backup"), h("div", {class: "stack"},
    owner() && h("section", {class: "panel stack"}, h("h2", {}, "The shop"), settingsForm("Save", () => show(true))),
    owner() && peoplePanel(),
    h("section", {class: "panel stack"}, h("h2", {}, "Tables for a spreadsheet"), h("p", {}, "Products can be changed in a spreadsheet and read back under Products. The code, or without one the name, says which product a line is."),
      h("div", {class: "actions"}, h("a", {class: "btn", href: "/products.csv"}, "Products"), h("a", {class: "btn", href: "/orders.csv"}, "Orders"), h("a", {class: "btn", href: "/invoices.csv"}, "Invoices"), h("a", {class: "btn", href: "/history.csv"}, "Shelf history"))))];
}

// ---------- people ----------
function peoplePanel() {
  return h("section", {class: "panel stack"}, h("h2", {}, "People"),
    h("p", {}, all.guarded ? "Everybody logs in with a name of their own, and it is written down who did what. Only owners change products, prices, the shop and this list." : "Nobody has to log in. If several people work here, add them: then it is written down who did what, and only owners change products and prices. Start with yourself."),
    all.people.length > 0 && h("div", {}, all.people.map(p => h("div", {class: "row"}, h("span", {}, p.name, " ", pill(p.owner ? "Owner" : "Staff")), h("button", {class: "btn", onclick: () => personDialog(p)}, "New password"), h("button", {class: "btn danger", onclick: () => removeDialog(p)}, "Remove")))),
    h("div", {class: "actions"}, h("button", {class: "btn", onclick: () => personDialog()}, all.guarded ? "Add somebody" : "Add yourself")));
}
const secret = (label, hint, kind) => { const f = field("password", label, "", {wide: true, hint}); const i = f.querySelector("input"); i.type = "password"; i.autocomplete = kind; return f; };
function personDialog(p) {
  const first = !all.guarded;
  open(form(p ? `A new password for ${p.name}` : first ? "Add yourself" : "Add somebody", p ? "Save" : "Add", h("div", {class: "fields"},
    !p && field("name", "Name", "", {wide: true}), secret("Password", "At least 8 characters.", "new-password"),
    !p && !first && h("label", {class: "check wide"}, h("input", {type: "checkbox", name: "owner"}), "An owner, who may change everything")),
    async f => { await ask("/api/people", {name: p ? p.name : f.name, password: f.password, owner: p ? p.owner : first || f.owner === "on"}); await load(); dialog.close(); say(p ? "The new password counts from now on." : first ? "From now on everybody has to log in." : `${f.name} can log in now.`); show(true); }, true));
}
function removeDialog(p) {
  open(form(`Remove ${p.name}?`, "Remove", [h("p", {}, all.people.length === 1 ? "Then nobody is on the list, and everybody at this computer may do everything again." : "They cannot log in any more. What they did stays in the history.")],
    async () => { await ask("/api/people-remove", {name: p.name}); dialog.close(); await load(); say(`${p.name} is removed.`); show(true); }, true));
}
function showLogin() {
  turn++; if (dialog.open) dialog.close();
  $("side").hidden = $("menu").hidden = $("note").hidden = true; document.title = "Log in";
  main.replaceChildren(h("div", {class: "login"}, title("Log in"), form("", "Log in", h("div", {class: "fields"}, put(field("name", "Name", "", {wide: true}), {}, []), secret("Password", "", "current-password")),
    async f => { await ask("/api/login", f); draft = null; await show(); }), h("p", {class: "meta"}, "Forgot the password? An owner can give you a new one.")));
  const n = main.querySelector("input"); n.autocomplete = "username"; n.focus();
}
$("logout").onclick = async () => { try { await ask("/api/logout", {}); } catch (x) { say(x.message, true); } showLogin(); };

// ---------- a barcode scanner ----------
// It is a keyboard to the computer: it types what it reads, much faster than a person, and then Enter. So it works wherever the cursor is, and what it
// typed into a field that has nothing to do with it is taken out again.
let burst = null, toOrder = null, counting = null;
const barcode = t => { const d = t.replace(/[ -]/g, ""); return /^\d{12}$/.test(d) ? "0" + d : /^(\d{8}|\d{13,14})$/.test(d) ? d : t.trim(); };
addEventListener("keydown", e => {
  if (e.key === "Shift") return;
  if (e.ctrlKey || e.altKey || e.metaKey || e.isComposing) { burst = null; return; }
  const b = burst;
  if (e.key === "Enter" || e.key === "Tab") {
    burst = null;
    if (!b || b.text.length < 6 || e.timeStamp - b.last > 100 || (b.last - b.first) / (b.text.length - 1) > 35 || !all || all.first) return;
    e.preventDefault(); e.stopPropagation();
    if (b.field?.classList.contains("find")) find = b.value;
    else if (b.field) { b.field.value = b.value; b.field.dispatchEvent(new Event("input", {bubbles: true})); }
    const choices = main.querySelector(".choices"); if (choices) choices.hidden = true;       // they would lie on the order
    scanned(b.text);
  } else if (e.key.length !== 1) burst = null;
  else {
    const at = document.activeElement;
    if (!b || e.timeStamp - b.last > 100) burst = {text: e.key, first: e.timeStamp, last: e.timeStamp, field: at?.matches("input, textarea") ? at : null, value: at?.value};
    else { b.text += e.key; b.last = e.timeStamp; }
  }
}, true);
function scanned(code) {
  const c = barcode(code), p = all.products.find(p => p.barcode === c) || all.products.find(p => p.sku && p.sku.toLowerCase() === c.toLowerCase());
  if (dialog.open) {
    const into = dialog.querySelector("[name=barcode]"), amount = dialog.querySelector("[name=amount]");
    if (into) into.value = c;
    else if (amount && p === counting) amount.value = String(Number(amount.value) + 1 || 1);       // one by one, as they come out of the box
    else if (amount) say(p ? `That is ${p.name}, not ${counting.name}.` : `No product has the barcode ${c}.`, true);
  } else if (!p && toOrder || !p && !owner()) say(`No product has the barcode ${c}.`, true);
  else if (!p) { productDialog(null, c); say(`No product has the barcode ${c} yet.`); }
  else if (toOrder && p.archived) say(`${p.name} is in the archive.`, true);
  else if (toOrder) toOrder(p);
  else location.hash = `#products/${p.id}`;
}

// ---------- which page ----------
let turn = 0, was = "";
async function show(stay) {
  const mine = ++turn, [, page, rest] = /^#?([a-z]*)\/?(.*)$/.exec(location.hash) || [], id = /^\d{1,15}$/.test(rest) ? Number(rest) : 0;
  if (!stay && was !== page) find = "";
  let kids;
  try {
    if (!all || !stay) await load();
    if (all.first) kids = owner() ? start() : [title("Not set up yet"), h("p", {}, "An owner has to name the shop first.")];
    else kids = await (page === "products" ? id ? product(id) : products(rest) : page === "orders" ? id ? order(id) : orders(rest) : page === "invoices" ? id ? invoice(id) : invoices() : page === "history" ? history() : page === "new" ? newOrder() : page === "shop" ? shopPage() : today());
  } catch (x) { if (x instanceof Away) return; kids = [title("This did not work"), h("p", {}, x.message), h("p", {}, h("button", {class: "btn", onclick: () => show()}, "Try again"))]; }
  if (mine !== turn) return;                     // somebody went on in the meantime
  was = page;
  if (page !== "new") toOrder = null;
  main.replaceChildren(...kids.flat().filter(Boolean));
  document.title = `${main.querySelector("h1").textContent}, ${all?.settings.shop || "Stock"}`;
  for (const a of document.querySelectorAll(".nav-item")) if (a.hash === `#${page === "new" ? "orders" : page || "today"}`) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  $("side").classList.remove("open"); $("menu").setAttribute("aria-expanded", "false");
  if (!stay) { scrollTo(0, 0); if (page !== "new") main.focus({preventScroll: true}); }
}
$("menu").onclick = () => $("menu").setAttribute("aria-expanded", $("side").classList.toggle("open"));
addEventListener("hashchange", () => show());
show();
