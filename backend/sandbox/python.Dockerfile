FROM python:3.13-slim

RUN pip install --no-cache-dir pytest==8.3.4 ruff==0.8.4

WORKDIR /workspace
