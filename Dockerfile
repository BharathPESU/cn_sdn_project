FROM python:3.9-slim

RUN apt-get update && apt-get install -y \
    gcc \
    python3-dev \
    libxml2-dev \
    libxslt1-dev \
    zlib1g-dev \
    git \
    && rm -rf /var/lib/apt/lists/*

# Ryu requires older setuptools (< 58.0.0) because it depends on easy_install in its hooks
# It also requires eventlet 0.30.2 because ALREADY_HANDLED was removed in newer versions
RUN pip install --no-cache-dir "setuptools<58.0.0" "wheel" "eventlet==0.30.2"
RUN pip install --no-cache-dir ryu

WORKDIR /app
COPY . /app

EXPOSE 6633 6653

ENTRYPOINT ["ryu-manager"]
CMD ["port_monitor.py", "--observe-links"]
