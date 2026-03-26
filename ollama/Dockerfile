FROM ollama/ollama:latest AS ollama

FROM ubuntu:22.04

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*

COPY --from=ollama /usr/bin/ollama /usr/bin/ollama
COPY --from=ollama /usr/lib/ollama/libggml-cpu-* /usr/lib/ollama/
COPY --from=ollama /usr/lib/ollama/libggml-base.so /usr/lib/ollama/libggml-base.so

ENV OLLAMA_HOST=0.0.0.0

EXPOSE 11434

COPY init.sh /init.sh

ENTRYPOINT ["/init.sh"]