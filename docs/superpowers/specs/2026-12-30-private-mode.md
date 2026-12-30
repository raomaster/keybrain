# Private mode: telemetry off, and kb status says where your notes go

Date: 2026-12-30. Status: done.

## Problem

KeyBrain says it is local, but two things could send data out without the user
knowing:

1. **onnxruntime telemetry.** ChromaDB computes embeddings with onnxruntime.
   Its official builds for Linux, macOS and Windows send usage events to
   Microsoft over HTTPS with the 1DS SDK, on by default. The endpoint
   `https://mobile.events.data.microsoft.com/OneCollector/1.0/` is in
   `libonnxruntime.so.1.32.0` (checked with `strings`), which explains the
   request seen during a first `kb index`.
2. **The model that files the inbox and answers `kb ask`.** With Claude Code or
   a cloud model in OpenCode, the notes go to that provider. That's a fair
   choice, but `kb status` never said so.

## Decisions

1. **Telemetry off by default.** `ORT_DISABLE_TELEMETRY=1` (onnxruntime) and
   `ANONYMIZED_TELEMETRY=False` (ChromaDB) are set before either loads: in
   bin/kb_paths.py (imported by every Python command before ChromaDB), in
   bin/kb_embed.py, and exported by `kb` and kb.ps1 for everything they run.
   Each uses setdefault, so a value you set yourself wins.
   onnxruntime's Privacy.md: "Set `ORT_DISABLE_TELEMETRY=1` before ONNX Runtime
   initializes. On all builds with 1DS telemetry, this prevents the uploader,
   events, and persistent device identifier from being created". ChromaDB
   1.5.9's product telemetry client is already a no-op; the variable is set in
   case an older or newer release sends it.
2. **`kb status` has a Privacy section** (and `privacy` in `kb status --json`):
   search on this computer, and for filing and for `kb ask` the agent, the
   model and whether notes leave the computer. Local means an OpenCode model
   from Ollama, LM Studio or llama.cpp; Claude Code means Anthropic; another
   provider prefix names that provider; no model means the agent's own default,
   which KeyBrain can't see, and it says so. "Everything stays on this
   computer" only when both are local and telemetry is off.
3. **The fix is a command.** When something leaves the computer it shows
   `kb init --model ollama/<model>`, in line with "errors that name the fix".

## Not done

- A first `kb index` still downloads the embedding model (ChromaDB's
  all-MiniLM-L6-v2 from its S3 bucket, or the optional multilingual model from
  Hugging Face). That is a download, not telemetry; after it, search works
  offline.
- KeyBrain can't see which model OpenCode uses by default.

## Sources

- onnxruntime 1.32.0 wheel, `onnxruntime/Privacy.md`, sections "Official
  Builds" and "Disabling Telemetry" (read 2026-12-30); also
  https://github.com/microsoft/onnxruntime/blob/main/docs/Privacy.md
- ChromaDB 1.5.9, `chromadb/config.py` (`anonymized_telemetry`) and
  `chromadb/telemetry/product/posthog.py`.
- GStreamer issue asking to disable onnxruntime telemetry for the same reason:
  https://gitlab.freedesktop.org/gstreamer/gstreamer/-/issues/3206
