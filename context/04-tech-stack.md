# 04 · Tech stack

Versions are the ones installed on the development machine (Windows).

## Runtime

| Tool | Why | Version |
|---|---|---|
| Python | Backend, agents, ETL, mock APIs | 3.12.10 |
| Node.js | Frontend dev server and build | 24.11.1 |
| PostgreSQL | Demo data, car-sales data, ImpactMesh's own records | 18.1 |
| Ollama + qwen2.5:7b | Local LLM for narratives (optional) | 0.40.21 |
| OpenAI API (gpt-4o-mini) | Optional LLM; used by the assistant when a key is set | key in `backend/.env` |
| Git | Version control | 2.52.0 |
| Terraform + AWS CLI | AWS deployment (`backend/terraform`, `frontend/terraform`) | 1.6+ / 2.x |

## Backend (Python packages)

| Package | Why | Version |
|---|---|---|
| FastAPI | HTTP API | 0.165.2 |
| uvicorn | ASGI server | 0.55.0 |
| LangGraph | Agent workflow, three agents in parallel | 1.2.25 |
| mcp | Read-only PostgreSQL MCP server and client | 2.3.0 |
| psycopg (3) | PostgreSQL driver and pool | 3.3.9 |
| SQLAlchemy | Writing uploaded CSV/Excel into tables | 2.1.10 |
| pandas | Reading uploads | 3.1.2 |
| pydantic / pydantic-settings | Request validation / `backend/.env` settings | 2.14.4 / 2.16.4 |
| httpx | Calls to LLMs, mock APIs, replays | 0.29.0 |
| jsonschema | API responses vs their OpenAPI contract | 4.26.0 |
| ChromaDB | Vector store for RAG | 1.5.9 |
| onnxruntime | Local embeddings (`EMBEDDING_BACKEND=onnx`) | 1.32.0 |
| pytest / ruff | Tests / linting | 9.2.0 / 0.17.6 |

## Frontend (npm packages)

| Package | Why | Version |
|---|---|---|
| React | UI | 19.3.1 |
| TypeScript | Types (`tsc -b` in the build) | 7.0.2 |
| Vite | Dev server, `/api` proxy, build | 8.4.1 |
| Tailwind CSS | Styling with theme tokens | 4.3.5 |
| React Router | Routes, lazy pages | 7.18.7 |
| framer-motion | Page and list animations, assistant panel slide-in | 15.0.1 |
| three.js | 3D hero on the Discover page | 0.187.0 |
| @react-three/fiber / drei | React bindings and helpers for the 3D hero | 9.8.2 / 10.7.9 |
| oxlint | Linting (`npm run lint`) | 1.96.0 |

The start-up splash uses CSS animations only.

## Fonts and design

Inter, Space Grotesk, JetBrains Mono (app); Archivo, IBM Plex Mono (start-up splash only), from Google Fonts.
Colours and themes in `frontend/src/styles/tokens.css`.
