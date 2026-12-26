# PostgreSQL

`lib.fang` is a client in one file of Fang, with nothing to install or link: copy it into your project and `use "lib"`.

```
let db = must(pg_open("postgres://ann:secret@localhost/shop"))
let old = must(db.all<User>("select id, name from users where age > $1", ["60"]))     // rows as structs
let n = must(db.run("update users set age = age + 1 where id = $1", ["7"])).changed
let r = db.together(|| { ... })                                                       // all or nothing
```

- Values travel beside the SQL (`$1`), so they cannot change it.
- Logs in with SCRAM-SHA-256, which never sends the password. Older ways (md5, clear text) are refused.
- To other computers the connection is encrypted (TLS 1.3, by Fang's own `std/tls`), and the server must prove who it is. If its
  certificate is your own, name the file in `SSL_CERT_FILE`. `?sslmode=disable` at the end of the address turns this off.
- One command may take 30 seconds with its whole answer; `db.limit(300)` allows more. After that the connection is over.
- The server has to prove that it knows the password too, and an answer that makes no sense is an error, not a crash.
- In a web server, open the connection inside `req.work(|| ...)`, so that a slow query holds nobody up.

`fang run main.fang postgres://...` tries it out, `test.py fang` does so with a database of its own if PostgreSQL is installed.
