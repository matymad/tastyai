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
