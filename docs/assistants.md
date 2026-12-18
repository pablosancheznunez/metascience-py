# AI assistants (MCP)

metascience can be used by an AI assistant, such as Claude, through the
[Model Context Protocol](https://modelcontextprotocol.io). The assistant then
loads data, asks the ready questions of the studio and saves the answers,
while every step is written as Python code you can check and run again
without it.

```bash
pip install "metascience[mcp]"
metascience mcp          # the assistant starts this; you do not need to
```

In Claude Desktop, add it to `claude_desktop_config.json`:

```json
{"mcpServers": {"metascience": {"command": "metascience", "args": ["mcp"]}}}
```

In Claude Code: `claude mcp add metascience -- metascience mcp`.

## Tools

| Tool | What it does |
| --- | --- |
| `load_example` | Loads the 500 example articles |
| `search_openalex` | Downloads works from OpenAlex by words, years and type |
| `read_files` | Reads exports (WoS, Scopus, Dimensions, Lens, PubMed, bibliometrix), completed with OpenAlex |
| `load_dois` | Looks a list of DOIs up in OpenAlex |
| `summary` | How many works, years, main sources and countries |
| `questions` | The ready questions |
| `answer` | Runs a question: tables and methods text |
| `save_answer` | Writes the results pack (report, Excel, code, methods) |
| `methods` | The methods text of everything done |
| `script` | The Python code of everything done |

The server keeps one set of works per conversation, in memory, on your
computer. The tools are methods of `metascience.mcp_server.Assistant`, which
works without the MCP library too.
