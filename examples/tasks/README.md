# Tasks

A web app in one Fang file: accounts, sessions, a JSON API, a page and storage.

```
fang run main.fang              # http://127.0.0.1:8080, data in ./data
sh test.sh                      # starts it and tests it over the network
fang run --allow net,read,write main.fang    # and nothing else, enforced by the kernel
fang build main.fang -o app     # one static file, no libraries needed; page.html is inside
```

## Putting it on a server

1. Build with `--generic` if the server has another processor: `fang build --generic main.fang -o app`.
2. Copy `app` over and let systemd keep it running (it restarts after a crash; stored data survives one):

   ```
   [Service]
   ExecStart=/opt/tasks/app
   WorkingDirectory=/var/lib/tasks
   StateDirectory=tasks
   DynamicUser=yes
   Environment=PORT=8080 HOSTS=tasks.example.com
   Restart=always
   [Install]
   WantedBy=multi-user.target
   ```
3. `listen` speaks plain HTTP. `listen_auto` from `std/acme` speaks HTTPS and gets the certificate itself; `listen_tls_on` from `std/https` takes one you have. Or put a web server that does HTTPS in front; for Caddy the whole
   configuration is `tasks.example.com { reverse_proxy 127.0.0.1:8080 }`. The app answers to this computer and to the names in `HOSTS` (several with commas between them), and to others with 421. Limit login attempts there too.
4. Back up `data/tasks.db` by copying it.
