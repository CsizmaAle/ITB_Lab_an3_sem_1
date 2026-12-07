# Build environment for btcdeb (Debian 12, GCC 12), pinned to the exact image digest
FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      git build-essential autoconf automake libtool pkg-config ca-certificates \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /Unit_06
