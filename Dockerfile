# =============================================================================
# Motif2Gene – Docker image
#
# Bundles: Python 3.11, Bowtie2, MEME Suite, Streamlit
# Usage:   docker compose up --build
#          Open http://localhost:8501
# =============================================================================
FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8

# ---- System packages --------------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.11 python3.11-venv python3-pip \
    bowtie2 \
    wget curl build-essential zlib1g-dev \
    libxml2-dev libxslt1-dev ghostscript \
    libxml-parser-perl libxml-sax-expat-perl \
    && rm -rf /var/lib/apt/lists/*

# Make python3.11 the default python/python3
RUN update-alternatives --install /usr/bin/python python /usr/bin/python3.11 1 && \
    update-alternatives --install /usr/bin/python3 python3 /usr/bin/python3.11 1

# ---- MEME Suite (compile from source) --------------------------------------
ARG MEME_VERSION=5.5.5
RUN cd /tmp && \
    wget -q "https://meme-suite.org/meme/meme-software/${MEME_VERSION}/meme-${MEME_VERSION}.tar.gz" && \
    tar xzf meme-${MEME_VERSION}.tar.gz && \
    cd meme-${MEME_VERSION} && \
    ./configure --prefix=/opt/meme --enable-build-libxml2 --enable-build-libxslt && \
    make -j$(nproc) && \
    make install && \
    rm -rf /tmp/meme-${MEME_VERSION}*

ENV PATH="/opt/meme/bin:/opt/meme/libexec/meme-${MEME_VERSION}:${PATH}"

# ---- JASPAR Fungi motif database (for TOMTOM) --------------------------------
RUN mkdir -p /opt/jaspar && \
    wget -q "https://jaspar.elixir.no/download/data/2024/CORE/JASPAR2024_CORE_fungi_non-redundant_pfms_meme.txt" \
         -O /opt/jaspar/JASPAR2024_CORE_fungi.meme || \
    echo "JASPAR download failed; user must upload database manually."

ENV JASPAR_DB="/opt/jaspar/JASPAR2024_CORE_fungi.meme"

# ---- Python dependencies ----------------------------------------------------
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---- Application code -------------------------------------------------------
COPY motif2gene/ ./motif2gene/
COPY .streamlit/config.toml ./.streamlit/config.toml
COPY app.py run_pipeline.py .

# ---- Runtime ----------------------------------------------------------------
EXPOSE 8501

HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

CMD ["streamlit", "run", "app.py", \
     "--server.address=0.0.0.0", \
     "--server.port=8501", \
     "--browser.gatherUsageStats=false"]
