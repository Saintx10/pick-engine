#!/usr/bin/env bash
# KEEP: Cloudflare's build command (set in its dashboard, not in this repo) runs this before every deploy.
# Build the phone app for hosting. Only the app and today's public output are
# copied: the engine, dossiers and brain stay private.
set -e
rm -rf dist && mkdir -p dist
cp -r app/index.html app/manifest.webmanifest app/sw.js app/icon.svg app/icons dist/
cp app/history.json dist/ 2>/dev/null || true
cp data/picks/latest.json dist/ 2>/dev/null || true
cp data/journal/summary.json dist/ 2>/dev/null || true
