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
- The connection is not encrypted: use it on the same machine or in a network you trust.
- In a web server, open the connection inside `req.work(|| ...)`, so that a slow query holds nobody up.

`fang run main.fang postgres://...` tries it out, `test.py fang` does so with a database of its own if PostgreSQL is installed.
