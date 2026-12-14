# Bonik Bondhu AI — our own advisor model on a free HF Space (SUG-74, OWN_AI_PLAN §5).
# llama.cpp's own server image; the GGUF comes from the private model repo at start (Space secret HF_TOKEN),
# so no large file lives in this repo. Space secrets: HF_TOKEN (read), OWN_AI_KEY (the app's bearer key).
FROM ghcr.io/ggml-org/llama.cpp:server
COPY start.sh /start.sh
RUN chmod +x /start.sh
ENV MODEL_REPO=safayetAbir/bonik-bondhu-ai MODEL_FILE=bb-advisor-q4_k_m.gguf
EXPOSE 7860
ENTRYPOINT ["/start.sh"]
