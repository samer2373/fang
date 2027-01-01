# Tools for an AI agent

An MCP server with two tools, `search` and `read`, for the files of one folder. It can do nothing else, and you do not have to believe that:

```
fang audit main.fang                                          # what it can touch, and through which calls
fang test main.fang                                           # its tests, without a client
fang build --allow read --env none main.fang -o files         # refuses to build if it could do more, and the kernel holds it to that (Linux)
```

Tell your client to start `/full/path/to/files /the/folder`. Many read a file like this one (`.mcp.json` in Claude Code):

```json
{ "mcpServers": { "files": { "command": "/full/path/to/files", "args": ["/the/folder"] } } }
```

A tool is a function that takes a struct. The agent sees the comments behind its fields, so write them for it. `.Err("...")` tells the agent what to do differently.
What you `print` goes to standard error, where clients keep their logs.
