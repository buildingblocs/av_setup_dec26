# Build into the checkout only. Nothing is installed or started on the venue LAN.
PYTHON ?= /usr/bin/python3
R := RoomCast
V := $(R)/front/voice
P := $(R)/obs/plugins
export PYTHONDONTWRITEBYTECODE := 1
export OPENBLAS_NUM_THREADS := 1

.PHONY: build preview plugins direct check check-obs check-browser
build: preview plugins direct

# The offline voice renderer and the synthetic sentence the panel previews.
preview:
	$(CC) -std=gnu11 -O3 -fPIC -shared -o $(V)/preview.so $(V)/effects.c -lm
	$(PYTHON) $(V)/sample.py

plugins: preview
	sh $(V)/build.sh
	sh $(R)/front/standby/build.sh
	install -Dm755 $(V)/roomcast-voice.so $(P)/roomcast-voice/bin/64bit/roomcast-voice.so
	install -Dm755 $(R)/front/standby/roomcast-detector.so $(P)/roomcast-detector/bin/64bit/roomcast-detector.so

direct:
	bash $(R)/front/direct/build.sh

# Simulated controls only. No OBS, live mic, relay or remote room is needed.
check: preview
	@set -e; for t in first_start labels check_status controls test_replug test_lua levels; do \
		$(PYTHON) "$(R)/tests/$$t.py"; \
	done

check-obs: plugins
	bash $(R)/front/standby/try-test.sh
	cd $(R)/front && $(PYTHON) -m voice.test

check-browser:
	$(PYTHON) $(R)/tests/check_browser.py
