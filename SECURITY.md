# Security

## Reporting a hole

If you can make safe Fang code read or write memory that is not its own, get past `--allow` or `--env`, have the TLS client accept a false server, or start something by compiling or
adding a package, that is a hole. So is a server written with `std/http` that a request can stop, or that reads a request differently from the proxy in front of it.

Please do not open a public issue for it. Use "Report a vulnerability" on the [Security page](https://github.com/samer2373/fang/security) of the repository. A small program or file that shows it is worth more than a long text.
Say which version and system. You will be named in CHANGES.md if you like. This is a project of one person with AI models: there is no reward, and no promised time for an answer.

Wrong results, crashes of the compiler and refused programs are ordinary bugs: please open an issue.

## Which versions get repairs

The latest 1.x. What compiles with 1.0 goes on compiling with it, so there is no reason to stay on an older one.

## How far to trust it

Nobody outside the project has examined Fang. [docs/REVIEW.md](docs/REVIEW.md) is for whoever wants to be the first: what is promised, what it rests on, and where to begin.
[docs/ATTACKS.md](docs/ATTACKS.md) tells what the attackers we sent ourselves have found.
