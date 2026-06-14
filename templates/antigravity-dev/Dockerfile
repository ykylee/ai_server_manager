FROM ubuntu:24.04

# Install basic dependencies
RUN apt-get update && apt-get install -y \
    curl \
    git \
    sudo \
    locales \
    fonts-nanum \
    && rm -rf /var/lib/apt/lists/*

# Setup locale for Korean support
RUN locale-gen ko_KR.UTF-8
RUN echo "export LANG=ko_KR.UTF-8" >> /etc/bash.bashrc && \
    echo "export LANGUAGE=ko_KR:ko" >> /etc/bash.bashrc && \
    echo "export LC_ALL=ko_KR.UTF-8" >> /etc/bash.bashrc
ENV LANG=ko_KR.UTF-8
ENV LANGUAGE=ko_KR:ko
ENV LC_ALL=ko_KR.UTF-8

# Install Antigravity CLI (Hypothetical curl install based on Google tools pattern)
RUN curl -fsSL https://antigravity.google/install.sh | bash || true

# Setup user
RUN useradd -m -s /bin/bash coder && \
    echo "coder ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers.d/coder

USER coder
WORKDIR /home/coder
