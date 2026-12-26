# Chat

A live chat in one file and one page: names, who is here, the last 100 lines kept in `chat.db`, reconnecting by itself.

```
fang run examples/chat/main.fang        # http://127.0.0.1:8080, PORT=9000 for another port
python3 examples/chat/test.py fang      # talks to it as two pages would
```

`main.fang` shows how WebSockets work in Fang: the page's messages come out of the same `srv.next()` as every other request.
