# syntax=docker/dockerfile:1
ARG RUST_VERSION=1.99.1

FROM rust:${RUST_VERSION}-slim-trixie AS chef
ENV RUSTUP_TOOLCHAIN=${RUST_VERSION}
RUN cargo install cargo-chef --locked
WORKDIR /app

FROM chef AS planner
COPY apps/rust-api .
RUN cargo chef prepare --recipe-path recipe.json

FROM chef AS builder
RUN apt-get update && apt-get install -y --no-install-recommends pkg-config cmake make python3 && rm -rf /var/lib/apt/lists/*
COPY --from=planner /app/recipe.json recipe.json
RUN cargo chef cook --release -p rb_bin_api -p rb_bin_worker -p rb_bin_cli --recipe-path recipe.json && \
    cargo chef cook -p rb_bin_game -p rb_bin_wanderers --profile game-release --recipe-path recipe.json
COPY apps/rust-api .
RUN python3 - <<'PY'
import re
PROVIDER = 'rustls::crypto::aws_lc_rs::default_provider().install_default()'
DEP = 'rustls = { version = "0.23", default-features = false, features = ["aws-lc-rs"] }\n'
BINS = ['api', 'game', 'cli', 'worker', 'wanderers']
for b in BINS:
    p = 'crates/bins/%s/Cargo.toml' % b
    s = open(p).read()
    if 'rustls =' not in s:
        assert '[dependencies]\n' in s, p
        open(p, 'w').write(s.replace('[dependencies]\n', '[dependencies]\n' + DEP, 1))
for b in BINS:
    p = 'crates/bins/%s/src/main.rs' % b
    s = open(p).read()
    if PROVIDER in s:
        continue
    m = re.search(r'^(?:async\s+)?fn\s+main\s*\(\s*\)(?:\s*->\s*[^{\n]+?)?\s*\{[ \t]*$', s, re.M)
    assert m, 'main not found in ' + p
    open(p, 'w').write(s[:m.end()] + '\n    let _ = ' + PROVIDER + ';' + s[m.end():])
PY
RUN sed -i 's/features = \["tokio-comp", "connection-manager"\]/features = ["tokio-comp", "connection-manager", "tokio-rustls-comp", "tls-rustls-insecure"]/' Cargo.toml && \
    cargo build --release -p rb_bin_api -p rb_bin_worker -p rb_bin_cli && \
    cargo build -p rb_bin_game -p rb_bin_wanderers --profile game-release
COPY content /content
# Chinese (deploy/unfinished-hand/zh): the content tools learn the language before they run.
COPY deploy/unfinished-hand/zh /zh
RUN python3 /zh/apply.py rust --content /content
RUN cargo run -q -p rb_bin_content_gen --profile game-release -- --content /content --out /content-gen --out-ts /tmp/content-ts

FROM node:24-bookworm-slim AS web
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git build-essential pkg-config cmake make python3 && rm -rf /var/lib/apt/lists/*
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain 1.99.1
ENV PATH="/root/.cargo/bin:${PATH}"
ENV RUSTUP_TOOLCHAIN=1.99.1
RUN rustup target add wasm32-unknown-unknown
RUN npm i -g pnpm@10.34.8
WORKDIR /app
COPY . .
RUN python3 - <<'PY'
p='apps/web/src/features/mmo/mmo-boot.tsx'
s=open(p).read()
old='if (built) return `${built}/v1`;'
new='if (built) return built.startsWith("/") ? built : `${built}/v1`;'
assert old in s, 'mmo-boot patch target not found'
open(p,'w').write(s.replace(old,new))
PY
# Chinese (deploy/unfinished-hand/zh/apply.py): the locale files, the default language and the site.
COPY deploy/unfinished-hand/zh /zh
RUN python3 /zh/apply.py web
RUN pnpm install --frozen-lockfile
RUN PIN=$(grep -A1 '^name = "wasm-bindgen"$' apps/rust-api/Cargo.lock | sed -n 's/^version = "\(.*\)"$/\1/p') && \
    cargo install wasm-bindgen-cli --version "=$PIN" --locked
ENV VITE_API_URL=/v1
RUN pnpm generate && pnpm --filter web build

FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl nginx supervisor bash && rm -rf /var/lib/apt/lists/*
COPY deploy/unfinished-hand/certs/valkey.crt /usr/local/share/ca-certificates/altare-valkey.crt
COPY deploy/unfinished-hand/certs/postgres.crt /usr/local/share/ca-certificates/altare-postgres.crt
RUN update-ca-certificates
COPY --from=builder /app/target/release/rb_bin_api /usr/local/bin/api
COPY --from=builder /app/target/release/rb_bin_worker /usr/local/bin/worker
COPY --from=builder /app/target/release/rb_bin_cli /usr/local/bin/cli
COPY --from=builder /app/target/game-release/rb_bin_game /usr/local/bin/game
COPY --from=builder /app/target/game-release/rb_bin_wanderers /usr/local/bin/wanderers
COPY --from=builder /content-gen/content.bin /usr/local/share/game/content.bin
COPY --from=builder /content-gen/wanderers.json /usr/local/share/game/wanderers.json
COPY --from=builder /content-gen/scrapers.json /usr/local/share/game/scrapers.json
COPY --from=web /app/apps/web/dist /app/web
COPY deploy/unfinished-hand/nginx.conf /etc/nginx/conf.d/default.conf
COPY deploy/unfinished-hand/security.conf /etc/nginx/snippets/security.conf
COPY deploy/unfinished-hand/robots.txt /app/web/robots.txt
COPY deploy/unfinished-hand/supervisord.conf /etc/supervisor/supervisord.conf
COPY deploy/unfinished-hand/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh && mkdir -p /etc/nginx/snippets && rm -f /etc/nginx/sites-enabled/default
ENV APP_ENV=production NODE_ENV=production TZ=UTC PORT=7001 LOG_LEVEL=info \
    DEPLOY_MODE=single CACHE_DRIVER=redis PUBSUB_DRIVER=redis QUEUE_DRIVER=redis \
    REDIS_KEY_PREFIX=app: TRUST_PROXY_HOPS=1 PUBLIC_API_DOCS=false \
    GAME_ENV=production GAME_SERVER_ID=prod-1 GAME_REGION=local GAME_DIRECTORY=redis \
    GAME_ZONES=1 GAME_BIND=0.0.0.0:7000 GAME_ADMIN_BIND=0.0.0.0:7002 \
    GAME_CONTENT_PATH=/usr/local/share/game/content.bin \
    AUTH_EMAIL_BYPASS=true SMS_PROVIDER=twilio \
    SMTP_HOST=localhost MAIL_FROM="The Unfinished Hand <no-reply@localhost>"
EXPOSE 8080
ENTRYPOINT ["/entrypoint.sh"]
