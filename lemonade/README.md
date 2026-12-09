# Maatsii Lemonade vision chart analyst

A local desk loop. Maatsii chart images go in. A vision model served by AMD Lemonade reads each image. The read comes back as JSON. `maatsii_match_setup` cross-checks the named setup.

The model stays on the machine. The chart bytes stay on the machine. A desk can run all session, 24 hours a day, 5 days a week, with no cloud vision call.

MIT license. Same license as the rest of this repo.

## Why local

Cloud vision sends every frame to someone else's GPU. These frames are live market structure. Lemonade serves an OpenAI compatible API on `localhost:13305`, picks a CPU, GPU, or NPU backend for the box, and keeps the weights local. The analyst then only needs the public Maatsii MCP connector, which does not use an API key.

Judged work for the AMD Lemonade Developer Challenge should stay open source, show a real Lemonade integration, and be useful to someone else. This project is that integration: multi desk vision reads, a cross-check against the 64 setup library, and a benchmark you can rerun.

## Architecture

```mermaid
flowchart LR
  desks[Chart desks]
  mcp[Maatsii MCP]
  images[Chart images]
  guide[Reading guide and setup cards]
  lemonade[Lemonade vision model]
  json[Structured JSON read]
  match[maatsii_match_setup]
  report[Cross check and benchmark]

  desks --> mcp
  mcp --> images
  images --> lemonade
  guide --> lemonade
  lemonade --> json
  json --> match
  match --> report
```

Live path:

1. `maatsii_reading_guide` and `maatsii_list_setups` (`detail=card`, `type=ALL`) load once per process.
2. Each desk calls `maatsii_get_group` with `image_mode=inline`. Desks run together.
3. Lemonade `POST /v1/chat/completions` gets a text prompt plus an `image_url` data URL.
4. The client parses trend, regression channel position, matched setup, confidence, and `vision_features`.
5. `maatsii_match_setup` receives those features, the chart interval, and the desk alias.
6. Agreement is a plain compare of the vision setup id and the matcher `best.id`. Both empty is agreement. A mismatch stays in the row. The matcher is a hint. It is not a probability.

Fixture path uses the same code with local PNGs and a canned vision stub. It does not open a socket. The PNGs are solid color stand-ins, not live market frames. The stub returns a fixed JSON read for each chart id. Live mode downloads the real JPEG from Maatsii.

## Tool fields

These names were read from the live Maatsii MCP server on 2026-12-09. The client does not invent argument names.

| Tool | Arguments this project sends |
| --- | --- |
| `maatsii_reading_guide` | none |
| `maatsii_list_setups` | `detail=card`, `type=ALL` |
| `maatsii_get_group` | `group`, `image_mode=inline`, optional `max_images`, optional `ids` |
| `maatsii_get_chart` | `id_or_ticker`, `image_mode=inline` |
| `maatsii_match_setup` | `vision_features`, `timeframes`, `groups_read`, `max_results` |

`vision_features` boolean flags, from `maatsii_get_concept`: `fan_support_test`, `fan_resistance_test`, `pullback_to_fan`, `green_fan_hold`, `red_fan_rejection`, `tick_absorption`, `stoprun_sweep`, `liquidity_sweep`, `fan_breakout`, `mean_reversion`, `mtf_squeeze`, `pin_bar`, `volume_spike`. Plus `dominant_bias`, `raw_vision_text`, and optional `conditions`.

Connector: `https://mcp.maatsii.com/mcp` (streamable HTTP, no auth). Official registry id: `com.maatsii/linreg`. Health: `https://mcp.maatsii.com/healthz`.

Group aliases such as `NQ` and `BTC` come from `maatsii_get_group`. The printed chart title is ground truth if it ever disagrees with a static map in this repo.

## Install Lemonade

Lemonade docs, current as of the `lemonade-sdk/lemonade` main branch:

* Server: https://github.com/lemonade-sdk/lemonade
* OpenAI API: https://lemonade-server.ai/docs/api/openai/
* Default base URL: `http://localhost:13305/v1`
* Image input: a `messages` content array with `type=text` and `type=image_url` (`data:` URL).
* Hardware: `GET /v1/system-info`
* Server status: `GET /v1/health`
* Models that accept images carry the `vision` label in `GET /v1/models`.

Ubuntu (stable PPA, from the Lemonade install guide):

```bash
sudo add-apt-repository ppa:lemonade-team/stable
sudo apt install lemonade-server
lemonade status
```

Other systems: https://github.com/lemonade-sdk/lemonade/blob/main/docs/guide/install/README.md

Pull a vision model. `Gemma-4-E2B-it-GGUF` is labeled `vision` and `hot` in the Lemonade server catalog. The API docs use `Qwen3.5-0.8B-GGUF` as the small image example. On Strix Halo the catalog includes `Qwen3.8-27B-ROCmFP4-STRIX-MTP` with a `vision` label. Confirm the id with `lemonade list` before you pull. Names move.

```bash
lemonade pull Gemma-4-E2B-it-GGUF
curl -s http://localhost:13305/v1/health
```

If `LEMONADE_API_KEY` is set on the server, pass the same value to this tool with `--api-key` or the `LEMONADE_API_KEY` env var. A default local server does not need a key.

Python side: 3.11 or newer. No third party packages.

```bash
export PYTHONPATH=lemonade
python3 -m maatsii_lemonade --help
```

Optional editable install, from the `lemonade/` directory:

```bash
pip install -e .
maatsii-lemonade demo
```

## Quickstart

Offline, from the repo root:

```bash
export PYTHONPATH=lemonade
python3 -m maatsii_lemonade demo
bash lemonade/scripts/demo.sh
```

You should see two desks, four charts, a cross-check line per chart, and `lemonade/demo-out/benchmark.md`.

Live:

```bash
export PYTHONPATH=lemonade
python3 -m maatsii_lemonade run \
  --desks NQ,BTC \
  --loops 1 \
  --workers 2 \
  --max-charts 2 \
  --model Gemma-4-E2B-it-GGUF
```

`--loops` is the service loop. Use a large loop count and `--pause-seconds 30` for a session. `--max-charts 0` asks Maatsii for every chart in the group. `--workers` is how many desks run at once.

Useful groups: `NQ`, `ES`, `YM`, `RTY`, `BTC`, `GOLD`, `VIX`, `PLTR`. The server accepts the alias. Unknown aliases return an MCP error.

## Benchmark

```bash
PYTHONPATH=lemonade python3 -m maatsii_lemonade bench \
  --fixture \
  --desks NQ,BTC \
  --loops 1 \
  --workers 2 \
  --out lemonade/benchmark-out
```

Drop `--fixture` to time a real Lemonade model. The command writes:

* `benchmark.json` summary plus per chart rows
* `benchmark.csv` one row per chart
* `benchmark.md` the summary you can paste into a writeup

Reported fields:

* charts read per minute
* latency p50 and p95 in milliseconds (end to end for that chart: vision read plus matcher)
* tokens per second (completion tokens divided by wall time)
* concurrent desks
* model id
* hardware from `GET /v1/system-info` when Lemonade is up (processor, memory, AMD GPU, NPU). Fixture mode labels the hardware as `fixture`. If system info is down, the tool records host CPU and memory instead.

Fixture timings measure the local stub. They are not GPU numbers. Put real Strix Halo numbers in the section below.

## Demo video

Paste the recording URL here.

Record `bash lemonade/scripts/demo.sh` for the offline path, then one live `run` if Lemonade is installed. Keep the terminal readable. Show `benchmark.md` at the end.

## Strix Halo results

Pending. Run the live benchmark on an AMD Ryzen AI Max+ 395 (Strix Halo, Radeon 8060S, `gfx1151`) and paste `benchmark.md` here.

Suggested model to try first: `Qwen3.8-27B-ROCmFP4-STRIX-MTP` if `lemonade list` still shows it with a `vision` label. Otherwise use the largest `vision` model that fits in memory.

| Field | Result |
| --- | --- |
| Date | |
| Lemonade version | |
| Model | |
| Charts per minute | |
| Latency p50 ms | |
| Latency p95 ms | |
| Tokens per second | |
| Concurrent desks | |

## Challenge status

Source: https://www.amd.com/en/developer/resources/technical-articles/2026/join-the-lemonade-developer-challenge.html

Checked 2026-12-09. The article is dated 2026-02-15 and was modified 2026-03-25. It does not publish a calendar end date. It says the challenge continues until supplies of the prize laptop are exhausted, and that supply is limited. The page was still up on the check date. That is not a promise that prizes remain.

What AMD asks for:

1. An open source project built with Lemonade. This repo is MIT.
2. Membership in the AMD AI Developer Program: https://www.amd.com/en/developer/ai-dev-program.html
3. The Lemonade Discord, channel `#AMDDevChallenge`: https://discord.gg/5xXzkMu8Zk
4. The submission form: https://account.amd.com/en/member/ai-dev-program/lemonade-challenge.html
5. A recorded demo or a link, which the page calls out as bonus points.

Judging, in the page's words: community impact (docs, clarity, usefulness), technical depth and quality, creativity. Example entries include an integration with a demo, and a performance eval with methodology, metrics, and results.

What is done in this repo: the integration, fixture mode, tests, CI, benchmark output, and these docs. What is not done: the AMD form, the Discord post, the demo recording, and a real Strix Halo benchmark. Those need Jason.

## What Jason still does

1. Install Lemonade and pull a vision model. Commands are above.
2. Run `python3 -m maatsii_lemonade run --desks NQ,BTC` once and confirm the JSON reads look sane on a real chart.
3. Record the demo. Paste the URL into the Demo video section.
4. On the Strix Halo box, run `bench` and paste `benchmark.md` into Strix Halo results.
5. Join the AMD AI Developer Program and the Discord channel.
6. Submit the form with this repo URL, the benchmark, and the video.

Maatsii MCP does not need a key. Lemonade does not need a key unless you set `LEMONADE_API_KEY` yourself.

## Commands

```text
python3 -m maatsii_lemonade demo
python3 -m maatsii_lemonade run --fixture --desks NQ,BTC --loops 2 --workers 2
python3 -m maatsii_lemonade bench --desks NQ --model Gemma-4-E2B-it-GGUF --out lemonade/benchmark-out
```

Env vars: `LEMONADE_BASE_URL`, `LEMONADE_MODEL`, `LEMONADE_API_KEY`, `MAATSII_MCP_URL`.

## Development

```bash
PYTHONPATH=lemonade python3 -m unittest discover -s lemonade/tests -v
```

CI is `.github/workflows/lemonade-ci.yml`. It runs that same command on Ubuntu with Python 3.12.

Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).
