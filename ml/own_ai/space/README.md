---
title: Bonik Bondhu AI
emoji: 🏪
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
license: apache-2.0
---

Our own small advisor model for Bonik Bondhu (fine-tuned from Qwen3, Apache-2.0) served by llama.cpp.
It only reads tool results the Bonik Bondhu app sends and writes a short reply; the app checks every number.
API: OpenAI-compatible `POST /v1/chat/completions` (bearer key required), `GET /health`.
