# Local API and Compose

From the repository root with the Windows environment installed, run

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

One worker keeps model memory bounded. The native UI uses a separate process. Only use a trusted computer. This is an unauthenticated local service, and other local processes can read results. Use the loopback address, avoid proxies and tunnels, and keep request bodies out of logs. Requests contain no credentials. API responses can contain private passages. Do not forward them.

```powershell
$base = "http://127.0.0.1:8000"
Invoke-RestMethod "$base/health"
$body = @{collection="harborlight";query="When does the archive backup run?"}
Invoke-RestMethod "$base/search" -Method Post -ContentType application/json -Body ($body | ConvertTo-Json)
$body.retrieval = "bm25"
$body.rewrite = "both"
$body.model = "qwen2.5:0.5b"
Invoke-RestMethod "$base/answer" -Method Post -ContentType application/json -Body ($body | ConvertTo-Json)
```

The existing two-field POST /search request still runs Keywords. JSON schema is local at [OpenAPI](http://127.0.0.1:8000/openapi.json). Interactive docs that fetch external scripts are disabled.

| Input | Values |
|---|---|
| collection | Required. harborlight or private |
| query | Required. 1–500 characters with a letter or digit |
| filename | Optional exact name from the selected folder, up to 255 characters. No path traversal or URL loading |
| retrieval | keyword (default), phrase, bm25, embeddings, combined or reranked. The previously rejected method field stays invalid |
| rewrite | original (default), rewrite or both |
| rewrite_model, rewrite_timeout | qwen2.5:0.5b or llama3.2, 1–60 seconds (default 15) |
| model | Answer only. qwen2.5:0.5b (default) or llama3.2 |
| nearby, repair | Answer only. Strict JSON booleans, both false by default. Same context and correction rules as the UI |

Search returns up to three results with IDs, text, filenames, headings, numbers, PDF pages, scores and applicable component ranks. The warnings list covers the selected scope. Rewriting status and the accepted search string are separate. Combined uses BM25 and embedding ranks. Both-query fusion uses original and rewritten ranks. For BM25-based methods the full selected collection contributes frequency statistics, just as in the UI. Only the requested file competes for result positions or supplies evidence. The legacy keyword API opens only the requested file when selected. Nearby context never moves to another file or page.

POST /answer adds status, answer, claims and model. Verified means the existing mechanical checks passed. Check the cited quote, file, page and paragraph range for relevance. A refusal keeps the retrieval results. No usable sentences means no model request. Generation has a 90-second socket timeout. A model outage with evidence returns an error. Rewriting failures retain the original search. Folio only uses the fixed local Ollama service and allowlisted models. There are no document mutation routes. File management stays local.

On `main`, `GET /health` returns `2.0.0` in `version` and `GET /openapi.json` reports the same value in `info.version`. The original `v2.0` tag reports `2.0.0-rc.1`. After pulling the update, restart the native API or rebuild the Compose services to see the new version.

`GET /health` also lists search methods, SQLite FTS5 support, packages, model assets and the availability of the two supported local models via [Ollama's model list](https://docs.ollama.com/api/tags). It never runs inference or opens documents. Corrupt or incompatible weights can still fail at load time. `GET /metrics` is for local process measurements. No question, filename, answer or arbitrary model name belongs in a metric.

Requests over 16 KiB return 413. Validation errors return 422 without echoing the input. Other codes include 404 for an unknown file, 429 for capacity, 503 for an unavailable collection or dependency, and 504 for an answer timeout. Read code and detail in the JSON error. Invalid Host headers are rejected by the outer middleware. Up to ten active search/answer calls share one model slot with a five-second queue limit. Heavy requests serialize to bound CPU and memory. A socket timeout does not guarantee cancellation inside Ollama.

## Docker Desktop

Use [the model setup instructions](setup.md#optional-local-answers) for one-time model preparation. Start Ollama locally. The default Compose file uses the lightweight target, while the [Compose override](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) selects a separate [CPU build stage](https://docs.docker.com/build/building/multi-stage/). Both map only loopback ports. Defaults are UI 8501 and API 8001. Use one configuration at a time.

```powershell
docker compose up --build -d --wait
docker compose down
docker compose -f compose.yaml -f compose.models.yaml up --build -d --wait
Invoke-RestMethod http://127.0.0.1:8001/health
docker compose -f compose.yaml -f compose.models.yaml down
```

The optional build downloads Linux Python dependencies. It mounts existing .models read-only and keeps vectors in a local named volume. It never pulls model weights. The read-only document mount defaults to private_notes. For a demo set FOLIO_NOTES_DIR to an empty local directory. Set FOLIO_MODELS_DIR to override the model root. Do not use untrusted mount sources. Volume contents remain sensitive after shutdown. Do not share the cache or include it in backup archives. Host Ollama must be reachable from Docker Desktop via host.docker.internal. Use the native loopback setup if unavailable. No configuration needs a public port.

## Keyword search from a notebook

Install the [Windows dependencies](setup.md#run-on-windows). From the project directory, start the local API in PowerShell and keep the terminal open:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

In a notebook on the same computer:

```python
import requests

response = requests.post(
    "http://127.0.0.1:8000/search",
    json={
        "collection": "private",
        "filename": "your-book.pdf",
        "query": "visual thinking",
    },
    timeout=60,
)
response.raise_for_status()
data = response.json()
for hit in data["results"]:
    print(hit["filename"], "page", hit["page"], "paragraph", hit["number"], hit["text"])
for warning in data["warnings"]:
    print(warning)
```

Use the exact filename shown under **My notes**. Omit `filename` to search all private notes. Use `"collection": "harborlight"` and omit the filename to search the demo. The original request reads the selected files, ranks with Keywords and returns up to three passages. Set `"retrieval": "bm25"` to change methods or POST the same request to `/answer` to ask the local model. The service has no login. Keep the loopback address and stop it with Ctrl+C.
