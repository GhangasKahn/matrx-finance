#!/usr/bin/env bash
set -euo pipefail

ollama pull qwen2.5:7b-instruct-q4_K_M
ollama pull deepseek-r1:8b-instruct-q4_K_M
ollama pull qwen2.5-coder:7b-instruct-q4_K_M
