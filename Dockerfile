# Auto-generated — installs runtime + test dependencies
FROM python:3.10-slim

# OS-level tooling needed by many Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
        git curl build-essential && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /repo
COPY . /repo

# Ensure pip + pytest are available
RUN python3 -m pip install --upgrade pip setuptools wheel && \
    python3 -m pip install pytest>=7.0

# Strategy 0: uv.lock — precise locked install
RUN python3 -m pip install uv 2>/dev/null || true
RUN if command -v uv >/dev/null 2>&1 && \
       uv export --frozen --no-hashes --all-groups --all-extras -o /tmp/_uv_reqs.txt 2>/dev/null; then \
        python3 -m pip install -r /tmp/_uv_reqs.txt 2>/dev/null || true; \
        rm -f /tmp/_uv_reqs.txt; \
    fi
RUN python3 -m pip install -e . 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e . 2>/dev/null \
    || true

# Base package install (editable)
RUN python3 -m pip install -e . 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e . 2>/dev/null \
    || python3 -m pip install . 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install . 2>/dev/null \
    || true

# Strategy 1a: pyproject.toml optional-dependencies
RUN python3 -m pip install -e ".[async]" 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e ".[async]" 2>/dev/null \
    || true
RUN python3 -m pip install -e ".[dotenv]" 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e ".[dotenv]" 2>/dev/null \
    || true

# Strategy 1b: PEP 735 dependency-group packages
RUN for pkg in "asgiref" \
    "cryptography" \
    "gha-update ; python_full_version >= '3.12'" \
    "greenlet" \
    "mypy" \
    "pallets-sphinx-themes" \
    "pre-commit" \
    "pre-commit-uv" \
    "pyright" \
    "pytest" \
    "python-dotenv" \
    "ruff" \
    "sphinx-autobuild" \
    "sphinx-tabs" \
    "sphinx<9" \
    "sphinxcontrib-log-cabinet" \
    "tox" \
    "tox-uv" \
    "types-contextvars" \
    "types-dataclasses"; do \
        python3 -m pip install "$pkg" 2>/dev/null || true; \
    done

# Editable install (no deps) — import resolves to /repo source
RUN python3 -m pip install -e . --no-deps 2>/dev/null \
    || SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 python3 -m pip install -e . --no-deps 2>/dev/null \
    || true

CMD ["python3"]
