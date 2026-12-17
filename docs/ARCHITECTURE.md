## 1. What the system does

TastyAI is a multi turn meal assistant. A user can asks for meal options in any language, refine or add constraints, compare options based on prep time and pick one provided option. Once picked, the assistant presents the meal with ingredients, instructions and an AI generated image. All translated into the user's language.

Catalog comes from RecipeLNG (2.3M dirty rows), filtered, cleaned, enriched with a LLM approximately 23k recipes loaded in a Vector database called Pinecone.

## 2. Architecture overview

### Runtime

```mermaid
flowchart LR
    userNode([User]) --> ui["Streamlit app"]
    ui -->|"AsyncBridge: one background event loop"| loadCtx
    subgraph orchGraph [LangGraph session graph]
        loadCtx["load_context: language lock + user profile"] --> orch["orchestrator agent (gpt-4o-mini)"]
        orch -->|"tool calls"| toolsNode["tools node"]
        toolsNode --> orch
        orch -->|"no tool call"| memWriter["memory_writer"]
    end
    toolsNode -->|"find_recipes"| searchAgent["search sub-agent: ReAct (gemini-2.5-flash-lite)"]
    toolsNode -->|"compare_recipes"| compareFn["compare_recipes: pure Python"]
    toolsNode -->|"present_recipe"| presentFn["present_recipe pipeline"]
    searchAgent -->|"MCP over HTTP"| mcpServer["recipe-catalog MCP server localhost:8001"]
    toolsNode -->|"get_recipe for numbers"| mcpServer
    presentFn -->|"get_recipe"| mcpServer
    mcpServer --> pineconeDb[("Pinecone: tastyai-recipes")]
    presentFn --> translateFn["translate card (judge role)"]
    presentFn --> imageApi["OpenRouter Images API"]
    memWriter --> storeDb[("memory.sqlite: UserProfile")]
    orchGraph -.-> checkpointDb[("checkpoints.sqlite: per thread")]
    orchGraph -.->|"traces"| langfuseNode["Langfuse"]
```

### Offline data pipeline

```mermaid
flowchart LR
    raw["RecipeNLG: 2,23M rows"] --> clean["pandas cleanup + prefilter (cap 60K)"]
    clean --> post["post-filter + dedupe + free signals"]
    post --> sample["diversity sample: 30K candidates"]
    sample --> enrich["LLM enrichment, 1 recipe per call"]
    enrich --> cache["enrichment.jsonl cache"]
    cache --> validate["deterministic validators"]
    validate --> catalog["recipes.parquet: ~23K"]
    catalog --> ingest["upsert, batches of 96 (max permitted by Pinecone)"]
    ingest --> pineconeDb[("Pinecone: tastyai-recipes")]
```

### LangGraph generated orchestrator diagram

* Can be found in docs\graphs\orchestrator.mmd

### LangGraph generated search agent diagram

* Can be found in docs\graphs\search_agent.mmd

## 3. Components: agents, tools and functions

- **Orchestrator (agent).** Main agent that chooses between searching, comparing, refining, presenting or answering directly. Those decisions are based on the conversation with the user. It owns session state so it remembers constraints and dietary restrictions across sessions.

- **Search (ReAct agent).** This agent searches, check results considering constraints and dietary restrictions. It refines the search or relaxes the constraints. It stops when it finds 2-3 matching meal options. The quality of results depends on the intermediate results, that's why a fixed pipeline or deterministic function can't work here.

- **`compare_recipes` (function).** Compares `total_minutes`, `carbs_g`, or `calories_kcal` between retrived options. No LLM call needed and missing values are reported as-is rather than gessing (or halucinating).

- **`present_recipe` (pipeline).** Data fetched via MPC. It builds a `RecipeCard` in markdown and generates or reuses an image based on the `recipe_id`.

## 4. Conversation context

**Graph state as the single source of truth.** It containts the messages, language, constraints, candidate recipes, selected recipe, recipe card (presentation) and the user profile (Name).

**Language lock on every session.** Lingua detects and locks the user language based on the first user message. The language is stored in the graph state.

**Long-term memory stores facts.** Transcript chats are not stored, just the facts that can be appended to the user profile.

**Memory writes are deterministic.** Updates on user profile using `merge_profile` method at `Profile Update`. Allergies and dietary restrictions are removed via explicit `retract` word in the chat.

## 5. MCP use and why

There's one MCP server running as a separate container called `recipe_catalog` using FastMCP (streamable HTTP) on 127.0.0.1:8001 that talks with Pinecone in a remote server. There are 3 tools the MCP implements:

| Tool | Returns |
|---|---|
| `search_recipes(query, cuisine, meal_type, diet_tags, max_minutes, max_carbs_g, max_calories, exclude_ingredients, exclude_ids, top_k)` | Compact summaries: id, title, constraint fields, 240-char description |
| `get_recipe(recipe_id)` | Full recipe for presentation, or `{"found": false}` |
| `list_facets()` | Cuisines, meal types, and diet tags present in the catalog |

### Why a MCP server?

**Pros**

- Agent agnostic search and Pinecone decoupling
- Vector search replacement with minimal changes
- Other tools can use the MPC search like pytest

**Cons or tradeoffs**

- Extra container that runs the service
- Latency added by calling `MCPAdapter(url)` to expose the tools list

**Not behind MCP**: image generation, memory, language detection and comparison.

## 6. Data pipeline

**From notebooks/01_profile_recipenlg.ipynb**

- 2,231,142 rows categorized by source: Gathered (1,643,098) and Recipes1M (588,044)
- No cook time, cuisine, servings, or nutrition anywhere in the source. This is the main gap the enrichment process has to fill.

A cleanup + prefilter step was applied to the whole dataset using pandas/NumPy, reducing the number of rows to 60K. In this process, dataset records were rejected/accepted considering titles of 3-100 chars, 3-20 ingredients and non-foods dropped. A sample of 30k recipes were selected afterwards, considering different demo keyworkds like lasagna, skillet, parmesan, etc. Lastly, arround 30k recipes were selected for ones that lack cuisine, diet, reliable time, and nutrition facts. `google/gemini-2.5-flash-lite` was selected for that purpose (one recipe per call) and it took arround 8 hours to get those 30K recipes down to 23K after validations. Enrichment cost was arround $4 USD in the process.

For the recipe index, Pinecone was selected due to the familiarity with the tool throughout the AI Course and a free-tier available to index arround 23k recipes. For the embeddings `llama-text-embed-v2` was selected for that purpose because it is the recommended dense model by Pinecone, it's multilingual and accepts longer inputs compared to `multilingual-e5-large`. The `search_text ` was embedded in pinecone and fields like `total_minutes`, `carbs_g`, `calories_kcal`, `cuisine`, `meal_types`, `diet_tags`, `ingredients`, `recipe_id` were added to the index for filtering.

## 7. Search agent behaviour

- Build with LangChain, accepts `SearchBrief` as query with hard constraints, soft preferences, excluding recipes already presented to the user.
- Outputs `SearchResult` with up to 3 candidates.
- Equiped with a system prompt that includes alergies, excludes already presented recipes and exclude ingredients from the constraints.

## 8. Concurrency and the UI

- StreamlitUI was used to build the Web UI. It runs the search script synchronously. LangGraph tools and the MCP are async but bound to the loop that created them.
- Each turn opens the SQLite checkpointer and store, invokes the graph, and closes them, so a restarted app resumes the same `thread_id`.

## 9. Models and observability

### 9.1 Model list

| Role | Model | Used by | Override |
|---|---|---|---|
| orchestrator | `openai/gpt-4o-mini` | orchestrator agent | — |
| search | `google/gemini-2.5-flash-lite` | search agent | `MODEL_SEARCH` |
| judge | `google/gemini-3.1-flash-lite` | memory writer, LLM-as-judge | — |
| image | `google/gemini-3.1-flash-lite-image` | Image generation API only (no chat) | — |
| enrichment | `google/gemini-2.5-flash-lite` | offline batch | `MODEL_ENRICHMENT` |

All chat models go through `ChatOpenAI` pointed at `https://openrouter.ai/api/v1` with `usage.include = true`, so each response carries OpenRouter's own cost.

### 9.2 Tracing

- Langfuse cloud (`https://us.cloud.langfuse.com`) was used through the LangChain `CallbackHandler`.
- Image costs are recorded as a separate `generate-image` generation, and only when a new image is produced.
- API keys are masked before any payload is sent to Langfuse.








