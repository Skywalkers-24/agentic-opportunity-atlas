# Always use Docker. The project folder is mounted at /app, so edits show up without a rebuild.
DOCKER ?= /Applications/Docker.app/Contents/Resources/bin/docker
export PATH := /Applications/Docker.app/Contents/Resources/bin:$(PATH)
IMG := agentic-opportunity-atlas
RUN := $(DOCKER) run --rm -v "$(PWD)":/app $(IMG)
.PHONY: image dev test static preview shell
image: ; $(DOCKER) build -t $(IMG) .
# The live dashboard (FastAPI) at http://127.0.0.1:8765, read-only
dev: ; $(DOCKER) run --rm -p 127.0.0.1:8765:8765 -v "$(PWD)":/app $(IMG) uvicorn dashboard.app:app --host 0.0.0.0 --port 8765
test: ; $(RUN) python -m pytest -q tests
# Build the static site into ./site (what GitHub Pages serves)
static: ; $(RUN) python scripts/build_static.py
# Serve ./site at http://127.0.0.1:8080
preview: static
	$(DOCKER) run --rm -p 127.0.0.1:8080:8080 -v "$(PWD)/site":/site:ro $(IMG) python -m http.server 8080 -d /site
shell: ; $(DOCKER) run --rm -it -v "$(PWD)":/app $(IMG) bash
