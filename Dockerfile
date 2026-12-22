FROM python:3.13.12-slim AS build
WORKDIR /app
RUN pip install --no-cache-dir uv==0.12.7
COPY pyproject.toml uv.lock ./
COPY artifacts/packages ./artifacts/packages
COPY migrations ./migrations
COPY scripts ./scripts
COPY supportops_platform ./supportops_platform
COPY agent/prompts ./agent/prompts
COPY infra/logging ./logcfg
ARG INSTALL_LIVE=false
ARG INSTALL_RAG=false
ENV FASTEMBED_CACHE_PATH=/app/models
RUN set -e; extras=""; \
    if [ "$INSTALL_LIVE" = "true" ]; then extras="$extras --extra live"; fi; \
    if [ "$INSTALL_RAG" = "true" ]; then extras="$extras --extra rag"; fi; \
    uv sync --locked --no-dev $extras; mkdir -p models; \
    if [ "$INSTALL_RAG" = "true" ]; then \
      .venv/bin/python -c "from supportops_platform.rag.embeddings import LocalEmbedder; LocalEmbedder().embed(['warm'])"; \
      echo "280b5fe103cc79d891d672f47826067835b7feed8b0b1865e34ed38f21719b49  $(find models -name model_quantized.onnx | head -1)" | sha256sum -c -; \
    fi

FROM python:3.13.12-slim
WORKDIR /app
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --home /app app
COPY --from=build --chown=app:app /app /app
RUN mkdir -p /app/artifacts && chown app:app /app/artifacts
USER 10001:10001
ENV LLM_MODE=fake
ENV FASTEMBED_CACHE_PATH=/app/models HF_HUB_OFFLINE=1
ENV PATH="/app/.venv/bin:$PATH"
CMD ["python","-m","uvicorn","supportops_platform.api.app:app","--host","0.0.0.0","--port","8000"]
