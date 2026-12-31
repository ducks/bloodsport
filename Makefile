RUN ?= bs01-20261231
CASE ?= A-P03-lw-xiong
PORT ?= 8765
PYTHON ?= python3
export PYTHONPATH := .
export PYTHONNOUSERSITE := 1
export RUN CASE
.PHONY: test doctor inventory fixtures-check smoke pilot verify replay report case site site-test release preview provision
test:
	$(PYTHON) -m unittest discover -s tests -v
doctor:
	$(PYTHON) pilot.py doctor
inventory:
	$(PYTHON) -c 'from suite import read; import re; d=read("inventory.json"); assert len({t["id"] for t in d})==len(d)>=11; assert all(re.fullmatch("[a-f0-9]{40}",t["commit"]) and t["url"]=="https://github.com/"+t["id"] and t["commit"] in t["sources"][0] for t in d); [print(t["id"], t["commit"], t["A"], t["B"]) for t in d]'
fixtures-check:
	$(PYTHON) -c 'from suite import suite; [print(k,v["name"],len(v["inputs"])-3,"additional") for k,v in suite(1).items()]'
provision:
	$(PYTHON) scripts/setup.py
smoke:
	$(PYTHON) smoke.py
pilot:
ifeq ($(RUN),bs02-20261231)
	$(PYTHON) -m verification.rerun
	$(PYTHON) -m verification.export report
else
	$(PYTHON) scripts/start.py
endif
report replay verify:
ifeq ($(RUN),bs02-20261231)
	$(PYTHON) -m verification.export $@
else
	$(PYTHON) report.py $@ "$$RUN"
endif
case:
ifeq ($(RUN),bs02-20261231)
	$(PYTHON) -m verification.export case
else
	$(PYTHON) report.py case "$$RUN" "$$CASE"
endif
SITE_PARENT = $(if $(filter bs02-20261231,$(RUN)),bs01-20261231,$(RUN))
site: verify
	$(PYTHON) preview.py "$(SITE_PARENT)"
site-test: site
	$(PYTHON) tests/refresh.py "$(SITE_PARENT)"
	bash scripts/site-test.sh "$(SITE_PARENT)"
preview: site
	$(PYTHON) -m http.server $(PORT) --bind 127.0.0.1 -d preview
release: test verify
	tar -czf "dist/bloodsport-$$RUN.tar.gz" LICENSE -C dist/bloodsport "$$RUN"
.PHONY: recheck
export INDEX
recheck:
	$(PYTHON) scripts/recheck.py

.PHONY: pages
pages:
	$(PYTHON) scripts/pages.py
