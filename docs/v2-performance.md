# Profiling the local API

Use the installed Python environment and keep other laptop work steady. No separate service is needed. The runner starts a dedicated Uvicorn server on an OS-assigned IPv4 loopback port, issues real HTTP requests, then closes the server. It accepts no target URL. It checks a fingerprint of the fictional practice questions and passages, uses a new temporary vector cache, and writes only aggregate measurements and output digests. A different corpus requires a separately reviewed benchmark.

## Reproduce

Use fresh names. The default is one client with 20 requests per lexical workload. Warm requests cycle through the 14 questions in order. Each method gets one separately recorded first call. A first call to a later method can reuse weights from earlier ones. Ollama may already be warm. Use a separate invocation per method to study cold starts.

```powershell
$py = ".\.venv\Scripts\python.exe"
$env:FOLIO_REUSE_DEMO = "0"
& $py load_test.py --run base1 --users 1 5 10 --requests 100 --workloads keyword bm25
& $py load_test.py --run base2 --users 1 --requests 14 --workloads bm25_answer
$env:FOLIO_REUSE_DEMO = "1"
& $py load_test.py --run trial1 --users 1 5 10 --requests 100 --workloads keyword bm25
& $py load_test.py --run trial2 --users 1 --requests 14 --workloads bm25_answer
$env:FOLIO_REUSE_DEMO = "0"
& $py load_test.py --run models1 --users 1 5 10 --requests 14 --workloads embeddings combined reranked invalid
& $py load_test.py --run local1 --users 1 5 --requests 10 --workloads rewrite answer
& $py load_test.py --run deadline1 --users 1 --requests 1 --workloads answer --timeout 0.001
```

The last command intentionally sets a one-millisecond client deadline and should stop with nonzero status. The server can finish an in-flight generation. This checks client behavior independently of the simulated API 504 regression. Invalid requests intentionally return 422 and count as failed HTTP requests. Other workloads expect 200. Errors stop the next level. The runner checks available RAM before each workload and level where supported, stopping below 1 GiB. Avoid other memory-heavy programs. It caps concurrent clients at ten and requests per level at 300. Clients wait for a response before taking another request. Short runs may finish before all client slots fill.

The isolated server uses an empty temporary directory for its private collection. To check this build without running any models, use `python load_test.py --run smoke1 --users 1 5 --requests 10 --workloads keyword bm25 invalid`.

## What the numbers mean

Client latency includes new connection setup and body parsing. Requests per second counts attempted requests divided by elapsed wall time. Median, nearest-rank p95 and maximum include errors. p99 is omitted below 100 samples. CPU is the runner and server's combined process CPU time divided by elapsed time and logical CPU count. Peak process memory is a running high-water mark, not the change caused by one workload. Ollama runs separately and is excluded from CPU and RAM. Neither simulated volume nor local throughput establishes real use.

The API exposes aggregate histograms at `/metrics`. Request time includes request handling, queuing and sending the response. Response timings use milliseconds and stop before serialization. Per-document events accumulate within each request. Stages overlap. For example, retrieval contains query embedding, vector search and any fusion. Index construction includes cache work and loading an encoder when required. Instruction filtering is timed within preparation and subsequent checks. Plain text separates reading from parsing. PDF and Word libraries interleave those operations, so the timer reports their combined duration. Unexecuted stages have no distribution. Never add overlapping timers.

Set `FOLIO_LOG=1` for structured operational events and `FOLIO_PROFILE=0` to disable detailed stage collection. Totals, bounded counters and standard response timings remain available. Use `--no-access-log` for Uvicorn. Labels contain no user content. Metrics reset when the process exits. A local scrape is sufficient. No external monitoring service is configured.

## The optimization decision

[Initial profile](../benchmarks/v2/performance/before/report.json) at ten clients showed median BM25 construction of 25.49 ms and ranking of 2.49 ms. The existing system already batches vectors, reuses model weights, saves per-file embeddings and retains private Streamlit indexes within each session. The API still constructed a fresh in-memory SQLite database per request. Hypothesis: reusing a matching demo database should reduce server time.

The trial retains at most one read-only demo BM25 index per process for original-query API requests. It rereads the documents, compares the actual parsed paragraphs including names, IDs and headings, applies filename scope on every search, and expires the entry on next use after five minutes. A lock protects database use and replacement. It bypasses collections over 500 paragraphs or 500,000 characters, all private collections and experimental modes. No questions or results are cached. It trades memory and lock contention for less repeated work. It starts disabled.

The initial run overlapped unrelated Docker build work. Use the following matched repeats on the same code for the decision. Compare [off](../benchmarks/v2/performance/repeat-off/report.json) and [on](../benchmarks/v2/performance/repeat-on/report.json). Each row has 100 successful requests per setting. All six ordered output digests matched, including the keyword controls. All 300 warm BM25 requests in the on run reused the database.

| BM25 clients | Server median ms off → on | Client median ms off → on | Client p95 ms off → on | Requests/s off → on |
|---|---|---|---|---|
| 1 | 2.21 → 1.66 | 4.50 → 4.45 | 21.02 → 24.05 | 140 → 98 |
| 5 | 12.89 → 8.62 | 17.95 → 15.31 | 32.63 → 30.48 | 259 → 296 |
| 10 | 34.44 → 17.49 | 45.16 → 35.51 | 57.55 → 58.37 | 216 → 250 |

Server time fell, especially with concurrent requests. Single-client throughput worsened, and ten-client p95 edged up. Even the unchanged keyword control varied from 299 to 351 requests/s at ten clients. These are short sequential experiments on one laptop. Keep reuse opt-in.

## Model workload

The [CPU run](../benchmarks/v2/performance/cpu/report.json) used 14 warm samples per level. The first embedding call took 27.56 s including 27.03 s of model setup and imports. Repeated single-client embedding searches took a median 19.16 ms. Each warm method and level reused 70/70 vector files. First reranker load added 235 ms after encoder setup. The single-client median cross-encoder pass alone took 130 ms.

| Workload | Median ms at 1 / 5 / 10 clients | p95 ms at 1 / 5 / 10 clients | HTTP outcomes |
|---|---|---|---|
| Embeddings | 19 / 91 / 130 | 55 / 101 / 185 | 42/42 OK |
| Combined | 19 / 95 / 150 | 25 / 98 / 191 | 42/42 OK |
| Reranked | 148 / 709 / 1043 | 185 / 823 / 1470 | 42/42 OK |
| Invalid request | 2 / 7 / 12 | 14 / 8 / 13 | 42/42 rejected |

The single inference slot limits CPU oversubscription. Longer queues explain much of the additional delay. The small sample means p95 equals the maximum for these runs.

### Local generation and rewriting

The [local Qwen run](../benchmarks/v2/performance/ollama/report.json) returned HTTP 200 for all 40 warm requests. Ten searches using both query variants took a median 261 ms with one client and 1,241 ms with five. Ten answer requests took 712 ms and 2,857 ms respectively. Each answer group returned four verified outputs and six refusals. The five-client median queue delay alone was 2,258 ms for answers. Process CPU excludes the separate Ollama service.

A [second capacity check](../benchmarks/v2/performance/ollama-capacity/report.json) repeated both workloads with `--users 1 5 10 --requests 10 --workloads rewrite answer`. Ten clients completed all ten rewrites but one answer request hit the five-second queue bound (HTTP 429). The answer failure rate was 1/10 at that level. The runner stopped as designed. Answer p95 was 5,539 ms across all ten attempts. Prefer one client for local generation. The [one-millisecond deadline check](../benchmarks/v2/performance/timeout-check/report.json) separately timed out on the first request, so it has no warm samples. These two reports intentionally have completed=false.

### Did the optimization preserve answers?

The 14-case BM25 answer runs [with reuse off](../benchmarks/v2/performance/answers-off/report.json) and [with reuse on](../benchmarks/v2/performance/answers-on/report.json) both produced five verified answers and nine refusals. The full output digests differed. Neither aggregate contains enough detail to identify that difference. A [paired diagnostic](../benchmarks/v2/performance/parity/report.json) then ran each of the same 14 questions off, on, on, off. All 14 had identical retrieval, prompt, draft, citation and displayed answer digests across settings. P14 made no model call. Run `python answer_parity.py --run investigate1` to repeat. This uses the FastAPI test client with real local Qwen, wrapping the live call to hash its input and output. It cannot prove deterministic inference or explain the first discrepancy. No answer speedup or semantic quality gain is claimed.
