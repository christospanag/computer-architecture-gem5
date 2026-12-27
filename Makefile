# Στατικά AArch64 binaries για τον gem5 (SE mode) και τον QEMU (user mode).
CC      = aarch64-linux-gnu-gcc
BIN     = bin
TARGETS = $(BIN)/sum_O2 $(BIN)/sum_O0 $(BIN)/hello_O2 $(BIN)/hello_O0 $(BIN)/auxv_O2

all: $(TARGETS)

$(BIN)/%_O2: src/%.c | $(BIN)
	$(CC) -O2 -static $< -o $@

$(BIN)/%_O0: src/%.c | $(BIN)
	$(CC) -O0 -static $< -o $@

$(BIN):
	mkdir -p $@

clean:
	rm -rf $(BIN)

.PHONY: all clean
