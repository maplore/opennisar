FROM debian:trixie-slim

ENV DEBIAN_FRONTEND=noninteractive \
    RUSTUP_HOME=/usr/local/rustup \
    CARGO_HOME=/usr/local/cargo \
    PATH=/usr/local/cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    CARGO_TARGET_DIR=/target

RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
    build-essential pkg-config ca-certificates curl git jq \
    libssl-dev libpq-dev postgresql-client \
    libhdf5-dev libhdf5-310 \
    libgdal-dev gdal-bin libgeos-dev libproj-dev \
    python3 python3-h5py python3-numpy python3-matplotlib python3-rasterio \
    && rm -rf /var/lib/apt/lists/*

RUN curl -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain stable --profile minimal \
    && rustup component add clippy rustfmt \
    && rustc --version && cargo --version

WORKDIR /workspace
CMD ["sleep", "infinity"]
