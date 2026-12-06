FROM node:22-bookworm-slim

RUN npm install --global typescript@7.0.2

WORKDIR /workspace
