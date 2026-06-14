FROM ubuntu:24.04

# Install basic dependencies
RUN apt-get update && apt-get install -y \
    curl \
    git \
    sudo \
    python3 \
    python3-pip \
    nodejs \
    npm \
    locales \
    fonts-nanum \
    && rm -rf /var/lib/apt/lists/*

# Setup locale for Korean support
RUN locale-gen ko_KR.UTF-8
RUN echo "export LANG=ko_KR.UTF-8" >> /etc/bash.bashrc && \
    echo "export LANGUAGE=ko_KR:ko" >> /etc/bash.bashrc && \
    echo "export LC_ALL=ko_KR.UTF-8" >> /etc/bash.bashrc && \
    echo "export GOOGLE_API_KEY=\$GOOGLE_API_KEY" >> /etc/bash.bashrc && \
    echo "export PI_API_KEY=\$PI_API_KEY" >> /etc/bash.bashrc
ENV LANG=ko_KR.UTF-8
ENV LANGUAGE=ko_KR:ko
ENV LC_ALL=ko_KR.UTF-8

# Install pi.dev CLI (based on typical npm installation if available, or direct binary)
# Note: pi.dev often uses a curl-to-bash or npm global install.
RUN npm install -g @pi-base/cli || true

# Setup user
RUN useradd -m -s /bin/bash coder && \
    echo "coder ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers.d/coder

USER coder
WORKDIR /home/coder
