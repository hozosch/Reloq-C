# Build the shared ECI core as an Apple XCFramework.
# Based on the Apple build approach in ReLoq Apple by Quinton Williams
# (https://github.com/Quinton1110/ReLoq-Apple, GPL-3.0-or-later).
# The source list matches the shared release ECI core.
.DEFAULT_GOAL := xcframework
SELF := $(abspath $(lastword $(MAKEFILE_LIST)))
ROOT := $(abspath $(dir $(SELF))/../..)
OUT ?= $(ROOT)/build/apple
OUT := $(abspath $(OUT))
PLATFORM ?= macos
ARCH ?= arm64
OPT ?= -O2 -flto=thin
RULE_OPT ?= -Os

# The simulator and macOS libraries are universal (Apple silicon and Intel).
ARCHS_ios := arm64
ARCHS_ios-sim := arm64 x86_64
ARCHS_macos := arm64 x86_64

ifeq ($(PLATFORM),ios)
SDK := iphoneos
TARGET := $(ARCH)-apple-ios16.0
else ifeq ($(PLATFORM),ios-sim)
SDK := iphonesimulator
TARGET := $(ARCH)-apple-ios16.0-simulator
else ifeq ($(PLATFORM),macos)
SDK := macosx
TARGET := $(ARCH)-apple-macos11.0
else
$(error PLATFORM must be ios, ios-sim or macos)
endif

CC := $(shell xcrun --sdk $(SDK) --find clang) -isysroot $(shell xcrun --sdk $(SDK) --show-sdk-path) -target $(TARGET)
AR := $(shell xcrun --find ar)
LIPO := $(shell xcrun --find lipo)
BUILD := $(OUT)/$(PLATFORM)/$(ARCH)
PLATFORM_LIB := $(OUT)/$(PLATFORM)/libreloq.a
RULES := $(BUILD)/rules/libreloq61.a
SOURCE := $(filter-out $(ROOT)/src/reloq_host.c $(ROOT)/src/reloq_voice_filter.c \
    $(ROOT)/src/reloq_orthography.c $(ROOT)/src/reloq_german_word_edges.c \
    $(ROOT)/src/reloq_english%.c, \
    $(wildcard $(ROOT)/src/*.c)) $(ROOT)/src/reloq_english_spr.c
OBJECTS := $(patsubst $(ROOT)/src/%.c,$(BUILD)/core/%.o,$(SOURCE))
# Mach-O retains db2lin's fixed-point table reference through the relocatable
# provider link even when that helper is unused. Match the Windows build's
# small table rather than bundling the legacy Klatt renderer tables.
OBJECTS += $(BUILD)/core/reloq_eci_fixed_math.o
PUBLIC_HEADERS := eci.h reloq_eci.h
CFLAGS := $(OPT) -std=c11 -Wall -Wextra -pedantic -pthread -ffunction-sections \
    -fdata-sections -ffp-contract=off -fvisibility=hidden -DECI_STATIC -MMD -MP -I$(ROOT)/include

.PHONY: lib arch-lib rules xcframework clean
# One library per platform, combining every architecture in ARCHS_<platform>.
lib:
	@set -e; for arch in $(ARCHS_$(PLATFORM)); do \
	    $(MAKE) -f $(SELF) PLATFORM=$(PLATFORM) ARCH=$$arch OUT=$(OUT) arch-lib; \
	done
	rm -f $(PLATFORM_LIB)
	$(LIPO) -create $(foreach arch,$(ARCHS_$(PLATFORM)),$(OUT)/$(PLATFORM)/$(arch)/libreloq.a) \
	    -output $(PLATFORM_LIB)
	@mkdir -p $(OUT)/$(PLATFORM)/Headers
	cp $(addprefix $(ROOT)/include/,$(PUBLIC_HEADERS)) $(OUT)/$(PLATFORM)/Headers/

arch-lib: $(BUILD)/libreloq.a

rules:
	$(MAKE) -C $(ROOT)/vendor/openevv61 -f Makefile.native BUILD='$(BUILD)/rules' \
	    CC='$(CC)' AR='$(AR)' OPT='$(OPT)' RULE_OPT='$(RULE_OPT)' PORT=posix
$(RULES): rules

$(BUILD)/core/%.o: $(ROOT)/src/%.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@
$(BUILD)/core/reloq_eci_fixed_math.o: $(ROOT)/eci/reloq_eci_fixed_math.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@
-include $(OBJECTS:.o=.d)

# Prelink the rule-provider archive and core once. The consuming application
# keeps its own app and extension signing separate from this static library.
$(BUILD)/reloq.o: $(OBJECTS) $(RULES)
	@mkdir -p $(BUILD)
	cp $(RULES) $(BUILD)/objects.a
	$(AR) rs $(BUILD)/objects.a $(OBJECTS) >/dev/null
	# Keep each symbol's existing visibility. An exported-symbol wildcard
	# would also match hidden provider internals such as eci2RealWorld,
	# which the Apple linker correctly refuses to export.
	$(CC) -r -nostdlib $(filter -flto%,$(OPT)) -Wl,-all_load $(BUILD)/objects.a -o $@
	rm -f $(BUILD)/objects.a

$(BUILD)/libreloq.a: $(BUILD)/reloq.o
	rm -f $@
	$(AR) rcs $@ $<

xcframework:
	$(MAKE) -f $(SELF) PLATFORM=ios OUT=$(OUT) lib
	$(MAKE) -f $(SELF) PLATFORM=ios-sim OUT=$(OUT) lib
	$(MAKE) -f $(SELF) PLATFORM=macos OUT=$(OUT) lib
	rm -rf $(OUT)/ReLoq.xcframework
	xcodebuild -create-xcframework \
	    -library $(OUT)/ios/libreloq.a -headers $(OUT)/ios/Headers \
	    -library $(OUT)/ios-sim/libreloq.a -headers $(OUT)/ios-sim/Headers \
	    -library $(OUT)/macos/libreloq.a -headers $(OUT)/macos/Headers \
	    -output $(OUT)/ReLoq.xcframework

clean:
	rm -rf $(OUT)
