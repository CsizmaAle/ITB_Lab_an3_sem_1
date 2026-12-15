FROM debian:bookworm-slim AS base

RUN apt-get update && apt-get install -y --no-install-recommends \
        git ca-certificates build-essential autoconf automake libtool pkg-config \
    && rm -rf /var/lib/apt/lists/*

FROM base AS fetch

ARG UPSTREAM_URL=https://github.com/kallewoof/btcdeb
ARG FORK_URL=https://github.com/Fineas/btcdeb
ARG UPSTREAM_REF=master
ARG FORK_REF=master

WORKDIR /src
RUN git clone "$UPSTREAM_URL" upstream && git -C upstream checkout "$UPSTREAM_REF" \
 && git clone "$FORK_URL" fork     && git -C fork     checkout "$FORK_REF"

RUN { echo "=== upstream $UPSTREAM_URL"; git -C upstream log -1 --format='%H %ci %s'; \
      echo "=== fork     $FORK_URL";     git -C fork     log -1 --format='%H %ci %s'; \
    } > /src/provenance.txt \
 && diff -ruN --exclude=.git upstream fork > /src/fork.patch || true \
 && diff -rqN --exclude=.git upstream fork > /src/fork.files || true \
 && wc -l /src/fork.patch

FROM fetch AS patched

RUN cd /src/fork \
 && sed -i 's/size_t is_single = 0;/size_t is_single = 1;/' debugger/interpreter.cpp \
 && sed -i 's/(vch1\[i\] != 0) is_single = 1;/(vch1[i] != 0) is_single = 0;/' debugger/interpreter.cpp \
 && grep -q 'for (size_t i = 1; i < vch1.size(); ++i) if (vch1\[i\] != 0) is_single = 0;' debugger/interpreter.cpp \
 && ! grep -q 'size_t is_single = 0;' debugger/interpreter.cpp \
 && git -c safe.directory='*' checkout f46ae488761222df12430b4cb3ebaa16ee92810f^ -- script/interpreter.cpp \
 && grep -q hardcodedScript script/interpreter.cpp \
 && diff -u /src/upstream/debugger/interpreter.cpp debugger/interpreter.cpp > /src/xor-fix.patch; \
    grep -n 'is_single' /src/fork/debugger/interpreter.cpp; \
    grep -n 'hardcodedScript' /src/fork/script/interpreter.cpp

FROM patched AS btcdeb

WORKDIR /src/fork
RUN ./autogen.sh && ./configure --disable-dependency-tracking && make -j"$(nproc)" \
 && make install && ldconfig

RUN useradd -m -u 1000 runner
USER runner
WORKDIR /work
CMD ["btcdeb", "--version"]
