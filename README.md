# TastyAI

## Run the chat

Dependencies:

1. Start the recipe catalog MCP so it listens on port 8001.
2. Start the chat:

```bash
uv run streamlit run app/streamlit_app.py
```

With Docker Compose, from the project directory:

```bash
docker compose up -d --build --force-recreate
```

That starts the catalog on port 8001 and the chat on port 8501. Open `http://localhost:8501`. The chat container calls the catalog at `http://catalog:8001/mcp`.

## Evaluate

The catalog MCP server must already be listening on port 8001. Then run a suite:

```bash
uv run python -m evals.run --suite smoke
uv run python -m evals.run --suite full
```

`smoke` is 5 conversations. `full` is all 20, including the smoke cases. Image generation stays off except for the one case tagged `image`, which is only in the full suite.
