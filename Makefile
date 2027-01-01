.DEFAULT_GOAL := help
STUDY ?= study
PORT ?= 8013
ZIP ?= exports/study.zip
export SAM_HOME := $(STUDY)
export FILE RUN ZIP PORT
UV := uv run --locked
APP := $(UV) sam-playground
EXCHANGE := $(UV) python -m sam_playground.exchange

.PHONY: help setup serve verify test status list share dataset experiment import
help:
	@echo "make serve                         Open the app on localhost (PORT=8013)"
	@echo "make setup | verify | test         Install, verify a delivery, or run tests"
	@echo "make status | list                 Show study progress or saved result IDs"
	@echo "make share ZIP=study.zip           Pack study data and results only"
	@echo "make dataset FILE=sample.lif ZIP=data.zip"
	@echo "make experiment RUN=trial-R2-H8 ZIP=H8.zip"
	@echo "make import ZIP=H8.zip             Load a study, dataset or result"
	@echo "Override STUDY=study to switch workspaces."
setup:
	uv sync --locked
serve:
	$(APP) serve --port "$$PORT"
verify:
	$(EXCHANGE) verify
test:
	$(UV) python -m unittest -q
status:
	$(APP) experiments status
list:
	$(EXCHANGE) list
share:
	$(EXCHANGE) share --zip "$$ZIP"
dataset:
	$(EXCHANGE) dataset --file "$$FILE" --zip "$$ZIP"
experiment:
	$(EXCHANGE) experiment --run "$$RUN" --zip "$$ZIP"
import:
	$(EXCHANGE) import --zip "$$ZIP"
