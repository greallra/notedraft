#!/usr/bin/env bash
# Builds infra/build/package/: the API code plus its dependencies, compiled for Lambda (Linux, arm64, Python 3.12).
# Terraform zips that folder. Run from anywhere: paths are relative to this script.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf build && mkdir -p build/package

# Exact versions from uv.lock, without dev tools (pytest, ruff, uvicorn) or the project itself.
(cd ../api && uv export --frozen --no-dev --no-emit-project --no-hashes -o ../infra/build/requirements.txt -q)

# Linux arm64 wheels, even though this runs on a Mac: pydantic-core etc. contain compiled code.
uv pip install -q -r build/requirements.txt --target build/package \
  --python-platform aarch64-manylinux2014 --python-version 3.12 --only-binary :all:

cp -R ../api/notedraft build/package/
find build/package -name __pycache__ -prune -exec rm -rf {} +
echo "built $(du -sh build/package | cut -f1) in infra/build/package"
