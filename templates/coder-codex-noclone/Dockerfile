FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
  ca-certificates \
  curl \
  git \
  jq \
  python3 \
  python3-pip \
  ripgrep \
  unzip \
  zsh \
  && rm -rf /var/lib/apt/lists/*

# Optional: install Node.js if your Codex CLI distribution needs npm-based install.
# RUN apt-get update && apt-get install -y nodejs npm && rm -rf /var/lib/apt/lists/*

# Keep workspace empty by default (no repo clone).
WORKDIR /workspace

# Useful shell defaults.
RUN useradd -m -s /bin/bash coder && chown -R coder:coder /workspace
USER coder

CMD ["sleep", "infinity"]
