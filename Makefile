# Makefile — the native tier's additive targets (PART 366).
#
# The Python packaging path is untouched: `make native` populates native/dist and
# `make manifest` pins what it finds. Nothing here is required to run the product;
# a host without a Rust toolchain keeps the pure-Python implementations.
PY       ?= python3
CARGO    ?= cargo
DIST     := native/dist
MANIFEST := adverge/native/manifest.json
SOEXT    := $(shell $(PY) -c "import sys;print({'linux':'so','darwin':'dylib'}.get(sys.platform.split('-')[0],'dll'))")

.PHONY: native native-crates native-bins manifest verify native-clean doctor-native

native: native-crates native-bins

native-crates:
	cd native/rust && $(CARGO) build --release --locked -p peerforge-abi \
	    -p peerforge-trace -p peerforge-canon -p peerforge-graph \
	    -p peerforge-pattern -p peerforge-embed -p peerforge-spawn
	mkdir -p $(DIST)
	for c in abi trace canon graph pattern embed spawn; do \
	  cp native/rust/target/release/libpeerforge_$$c.$(SOEXT) $(DIST)/ ; done

native-bins:
	cd native/rust && $(CARGO) build --release --locked -p pf-cli -p pf-stream -p pf-matrix
	mkdir -p $(DIST)
	cp native/rust/target/release/pf-cli    $(DIST)/
	cp native/rust/target/release/pf-stream $(DIST)/
	cp native/rust/target/release/pf-matrix $(DIST)/

manifest:
	$(PY) scripts/build_native.py --write-manifest

verify:
	$(PY) scripts/verify_native.py

doctor-native:
	$(PY) -m adverge.cli doctor --native --strict

native-clean:
	rm -rf $(DIST) native/rust/target
