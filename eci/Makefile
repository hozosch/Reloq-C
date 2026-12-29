.DELETE_ON_ERROR:
.DEFAULT_GOAL := all
CC ?= cc
CFLAGS ?= -O2 -std=c11 -Wall -Wextra -Werror -pedantic
# AArch64 Linux makes plain char unsigned. Keep the signed char of x64 and
# Android (which passes -fsigned-char itself) for host builds on Arm.
HOST_CHAR := $(if $(filter aarch64% arm%,$(shell $(CC) -dumpmachine 2>/dev/null)),-fsigned-char)
CFLAGS += $(HOST_CHAR)
SECTIONS := -ffunction-sections -fdata-sections
CPPFLAGS ?=
WINDOWS_ARCH ?= x64
WINDOWS_CC ?= $(if $(filter x86,$(WINDOWS_ARCH)),i686,x86_64)-w64-mingw32-gcc
WINDOWS_OBJDUMP ?= $(if $(filter x86,$(WINDOWS_ARCH)),i686,x86_64)-w64-mingw32-objdump
WINDOWS_CFLAGS ?= -O2 -std=c11 -Wall -Wextra -Werror -pedantic
WINDOWS_LDFLAGS ?= -static -Wl,--strip-all,--no-insert-timestamp
WINDOWS_BUILD ?= build/windows
WINDOWS_OUTPUT ?= eci.dll
WINDOWS_RULE_BUILD ?= build/windows-release
ANDROID_CC ?= aarch64-linux-android26-clang
ANDROID_AR ?= llvm-ar
ANDROID_BUILD ?= build/android-arm64
# NDK r30's complex.h expands the standard I macro to an imaginary literal.
ANDROID_CFLAGS := $(CFLAGS) -fsigned-char -Wno-c2y-extensions -Wno-c2x-extensions -Wno-gnu-imaginary-constant
# Keep component-test archives inexpensive; optimize the shipped provider
# across translation units, including its many small C rule primitives.
PROVIDER_OPT ?= -O3
PROVIDER_RULE_OPT ?= -Os
PROVIDER_LTO ?= -flto=4
# Our objects enforce -Werror at compilation. Keep upstream LTO diagnostics
# visible without turning its existing backtrack-flow warnings into errors.
PROVIDER_LINK := $(PROVIDER_OPT) $(PROVIDER_LTO) -fno-strict-aliasing -ffp-contract=off
RULES61 := ../vendor/openevv61/build/release/libreloq61.a
RULES61_WIN := ../vendor/openevv61/$(WINDOWS_RULE_BUILD)/libreloq61.a
RULES61_ANDROID := ../vendor/openevv61/build/android-arm64/libreloq61.a
RULES61_SOURCES := $(wildcard ../vendor/openevv61/src/*.c ../vendor/openevv61/src/*.h ../vendor/openevv61/src/*/*.c ../vendor/openevv61/src/*/*/*.c ../vendor/openevv61/src/*/*.h ../vendor/openevv61/src/*/*/*.h ../vendor/openevv61/include/*.h ../vendor/openevv61/lang/*/*.c ../vendor/openevv61/lang/*/*.h) ../vendor/openevv61/Makefile.native
RULES61_SOURCES += $(wildcard ../vendor/openevv61/rom/*/*.c ../vendor/openevv61/rom/*/*.h ../vendor/openevv61/rom/*/*.inc)
RULES61_SOURCES += ../src/reloq_voice_filter.c ../include/reloq_voice_filter.h
RULES61_SOURCES += ../include/reloq_voice_controls.h
RULES61_SOURCES += ../include/reloq_inline_tags.h ../include/reloq_cp1252.h ../include/reloq_catalan_characters.h
RULES61_SOURCES += ../include/reloq_state_names.h
RULES61_SOURCES += ../include/reloq_packed_set.h
RULES61_SOURCES += ../include/reloq_indexed_dict.h
RULES61_SOURCES += ../src/reloq_orthography.c ../include/reloq_orthography.h
RULES61_SOURCES += ../src/reloq_german_word_edges.c ../include/reloq_german_word_edges.h
RULES61_SOURCES += ../vendor/openevv61/src/reloq61_german_alphabet.inc ../include/reloq61_german_compounds.h
RULES61_SOURCES += $(wildcard ../vendor/openevv61/lang/dede61/*.inc)
RULES61_SOURCES += ../vendor/openevv61/src/reloq61_duration_math.h
RULES61_SOURCES += ../src/reloq_english_word_edges.c ../include/reloq_english_word_edges.h
RULES61_SOURCES += ../vendor/openevv61/src/reloq61_english_alphabet.inc
RULES61_SOURCES += ../vendor/openevv61/src/reloq61_latin_data.inc
RULES61_SOURCES += ../vendor/openevv61/src/reloq61_text_case.inc
RULES61_SOURCES += ../vendor/openevv61/src/reloq61_dictionary.inc
RULES61_SOURCES += ../vendor/openevv61/lang/kokr61/foreign_words_lexicon_kokr61.inc ../vendor/openevv61/lang/kokr61/foreign_units_kokr61.inc ../vendor/openevv61/lang/kokr61/foreign_expansions_kokr61.inc ../vendor/openevv61/lang/kokr61/foreign_vowels_kokr61.inc
$(RULES61): $(RULES61_SOURCES)
	$(MAKE) -C ../vendor/openevv61 -f Makefile.native BUILD=build/release OPT='$(PROVIDER_OPT) $(PROVIDER_LTO) $(HOST_CHAR)' RULE_OPT='$(PROVIDER_RULE_OPT)'
$(RULES61_WIN): $(RULES61_SOURCES)
	$(MAKE) -C ../vendor/openevv61 -f Makefile.native BUILD=$(WINDOWS_RULE_BUILD) OPT='$(PROVIDER_OPT) $(PROVIDER_LTO)' RULE_OPT='$(PROVIDER_RULE_OPT)' PORT=win32 CC=$(WINDOWS_CC) AR=$(patsubst %gcc-posix,%gcc-ar-posix,$(patsubst %gcc,%gcc-ar,$(WINDOWS_CC)))
$(RULES61_ANDROID): $(RULES61_SOURCES)
	$(MAKE) -C ../vendor/openevv61 -f Makefile.native BUILD='$(abspath $(dir $(RULES61_ANDROID)))' OPT='-O2 -fsigned-char' RULE_OPT='$(PROVIDER_RULE_OPT)' PORT=posix CC=$(ANDROID_CC) AR=$(ANDROID_AR)
libreloq_eci.so test_reloq_eci: $(RULES61)
$(WINDOWS_OUTPUT): $(RULES61_WIN)
libreloq_eci.so test_reloq_eci $(WINDOWS_OUTPUT): Makefile

# The ECI interface is compiled directly into the DLL with the independent
# numeric C engine. Neither the development host ABI nor an external helper
# process is needed by this target.
# The scalar endpoint filter is compiled once, with its provider adapter,
# so ordinary LTO can remove the temporary language-cell boundary as well.
SOURCE := $(filter-out ../src/reloq_host.c ../src/reloq_voice_filter.c ../src/reloq_orthography.c ../src/reloq_german_word_edges.c ../src/reloq_english%.c,$(wildcard ../src/*.c))
SOURCE += ../src/reloq_english_spr.c
HEADERS := $(wildcard ../src/reloq_english*.inc ../src/reloq_english*.h) ../src/reloq_unicode_data.inc
HEADERS += ../src/reloq_character_data.inc ../src/reloq_symbol_ranges.inc ../src/reloq_repeat_rules.h
HEADERS += ../src/reloq_german_inline_controls.inc ../src/reloq_german_roots85.inc
HEADERS += $(wildcard ../include/*.h) ../src/reloq_german_lexical_quantity.inc
HEADERS += ../src/reloq_core_internal.h
HEADERS += ../src/reloq_inline_word_controls.h
HEADERS += ../src/reloq_body_extension.h
HEADERS += $(wildcard ../src/*.inc)
HEADERS += ../src/reloq_german_ung_roles.inc ../src/reloq_german_el_roles.inc
HEADERS += ../src/reloq_german_t_quantity.inc ../src/reloq_german_stop_edges.inc
HEADERS += ../src/reloq_german_en_roles.inc ../src/reloq_german_en_head_roles.inc ../src/reloq_german_weak_ending_roles.inc
HEADERS += ../src/reloq_german_contextual_stems.inc
HEADERS += ../src/reloq_german_compound_classes.inc
HEADERS += ../src/reloq_german_compound_boundaries.inc
HEADERS += ../src/reloq_german_g_french74.inc ../src/reloq_german_g_affricate74.inc
HEADERS += ../src/reloq_german_prefix_protected74.inc ../src/reloq_german_compound_accent74.inc
HEADERS += ../src/reloq_german_feminine_protected75.inc ../src/reloq_german_predicative_modifiers75.inc ../src/reloq_german_da_focus75.inc

# Compile the public host separately. LTO belongs to the private language
# rules and Delta primitives, not to the acoustic composer or legacy ECI ABI.
OBJECTS := $(patsubst ../src/%.c,build/posix/%.o,$(SOURCE))
WINDOWS_OBJECTS := $(patsubst ../src/%.c,$(WINDOWS_BUILD)/%.o,$(SOURCE))
WINDOWS_OBJECTS += $(WINDOWS_BUILD)/reloq_eci_fixed_math.o
$(WINDOWS_BUILD)/reloq_eci_fixed_math.o: reloq_eci_fixed_math.c
	@mkdir -p $(dir $@)
	$(WINDOWS_CC) $(CPPFLAGS) $(WINDOWS_CFLAGS) $(SECTIONS) -c $< -o $@
ANDROID_OBJECTS := $(patsubst ../src/%.c,$(ANDROID_BUILD)/%.o,$(SOURCE))
$(ANDROID_BUILD)/%.o: ../src/%.c $(HEADERS)
	@mkdir -p $(dir $@)
	$(ANDROID_CC) $(CPPFLAGS) $(ANDROID_CFLAGS) $(SECTIONS) -ffp-contract=off -fPIC -fvisibility=hidden -I../include -c $< -o $@
$(ANDROID_BUILD)/reloq_jni.o: ../android/native/reloq_jni.c ../include/reloq_eci.h ../include/reloq_ssml.h ../include/reloq_unicode.h
	@mkdir -p $(dir $@)
	$(ANDROID_CC) $(ANDROID_CFLAGS) $(SECTIONS) -fPIC -fvisibility=hidden -I../include -c $< -o $@
libreloq_android.so: $(ANDROID_OBJECTS) $(ANDROID_BUILD)/reloq_jni.o $(RULES61_ANDROID)
	$(ANDROID_CC) -shared $^ -Wl,--gc-sections,--no-undefined,-z,max-page-size=16384 -lm -o $@
build/posix/%.o: ../src/%.c $(HEADERS)
	@mkdir -p $(dir $@)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(SECTIONS) -ffp-contract=off -fPIC -fvisibility=hidden -I../include -c $< -o $@
$(WINDOWS_BUILD)/%.o: ../src/%.c $(HEADERS) | check-windows-toolchain
	@mkdir -p $(dir $@)
	$(WINDOWS_CC) $(CPPFLAGS) $(WINDOWS_CFLAGS) $(SECTIONS) -ffp-contract=off -fvisibility=hidden -I../include -c $< -o $@

.PHONY: all test windows-x64 check-windows-toolchain clean
all: libreloq_eci.so

test_reloq_english_clock: ../tests/test_reloq_english_clock.c ../vendor/openevv61/src/reloq61_english_clock.c ../vendor/openevv61/src/reloq61_english_clock.h ../include/reloq_inline_tags.h
	$(CC) $(CFLAGS) -I../include -I../vendor/openevv61/src ../tests/test_reloq_english_clock.c ../vendor/openevv61/src/reloq61_english_clock.c -o $@
test_reloq_english_clock_arena: ../tests/test_reloq_english_clock.c ../vendor/openevv61/src/reloq61_english_clock.c ../vendor/openevv61/src/reloq61_english_clock.h ../vendor/openevv61/src/port/evv_arena.c ../vendor/openevv61/src/port/evv_land.c ../vendor/openevv61/src/port/evv_arena.h ../include/reloq_inline_tags.h
	$(CC) $(CFLAGS) -DEVV_ARENA=1 -I../include -I../vendor/openevv61/src -I../vendor/openevv61/src/port ../tests/test_reloq_english_clock.c ../vendor/openevv61/src/reloq61_english_clock.c ../vendor/openevv61/src/port/evv_arena.c ../vendor/openevv61/src/port/evv_land.c -pthread -lm -o $@

test_reloq_silence_cut: ../tests/test_reloq_silence_cut.c ../src/reloq_silence_cut.c ../include/reloq_silence_cut.h
	$(CC) $(CFLAGS) -I../include ../tests/test_reloq_silence_cut.c ../src/reloq_silence_cut.c -o $@

libreloq_eci.so: $(SOURCE) $(HEADERS) ../src/reloq_glottal_profiles.inc ../src/reloq_german_root_roles.inc ../src/reloq_german_weak_verb_roles.inc ../src/reloq_german_inflection_roles.inc ../src/reloq_german_glottal_lexicon.inc ../src/reloq_german_number_names.inc ../src/reloq_german_date_names.inc ../src/reloq_german_ie_roles.inc ../src/reloq_german_root_stress_roles.inc ../src/reloq_german_phrase_metadata.inc
	$(CC) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) -shared $(OBJECTS) $(RULES61) -pthread -Wl,--gc-sections,--no-undefined -lm -o $@

libreloq_eci.so: $(OBJECTS)

test_reloq_eci: ../tests/test_reloq_eci.c $(SOURCE) $(HEADERS) ../src/reloq_glottal_profiles.inc ../src/reloq_german_root_roles.inc ../src/reloq_german_weak_verb_roles.inc ../src/reloq_german_inflection_roles.inc ../src/reloq_german_glottal_lexicon.inc ../src/reloq_german_number_names.inc ../src/reloq_german_date_names.inc ../src/reloq_german_ie_roles.inc ../src/reloq_german_root_stress_roles.inc ../src/reloq_german_phrase_metadata.inc
	$(CC) $(CPPFLAGS) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) -I../include ../tests/test_reloq_eci.c $(OBJECTS) $(RULES61) -pthread -Wl,--gc-sections -lm -o $@

test_reloq_eci: $(OBJECTS)

test_reloq_german_context: ../tests/test_reloq_german_context.c $(OBJECTS) $(RULES61)
	$(CC) $(CPPFLAGS) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) -I../include $< $(OBJECTS) $(RULES61) -pthread -Wl,--gc-sections -lm -o $@

test_reloq_german_cancel: ../tests/test_reloq_german_cancel.c $(OBJECTS) $(RULES61)
	$(CC) $(CPPFLAGS) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) -I../include -I../vendor/openevv61/include -I../vendor/openevv61/src/port $< $(OBJECTS) $(RULES61) -pthread -Wl,--gc-sections,--wrap=reloq61_generate_phonemes -lm -o $@

test_reloq_converter_failure: ../tests/test_reloq_converter_failure.c $(OBJECTS) $(RULES61)
	$(CC) $(CPPFLAGS) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) -I../include $< $(OBJECTS) $(RULES61) -pthread -Wl,--gc-sections,--wrap=stw_createAudioConverter -lm -o $@

eci_converter_failure_probe.exe: ../tests/test_reloq_converter_failure.c $(WINDOWS_OBJECTS) $(RULES61_WIN)
	$(WINDOWS_CC) $(filter-out -Werror,$(WINDOWS_CFLAGS)) $(PROVIDER_LINK) $(SECTIONS) -I../include $< $(WINDOWS_OBJECTS) $(RULES61_WIN) $(WINDOWS_LDFLAGS) -Wl,--gc-sections,--wrap=stw_createAudioConverter -lm -o $@

test_reloq_hash_delete: ../tests/test_reloq_hash_delete.c $(RULES61)
	$(CC) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) -DEVV_ARENA=1 -I../vendor/openevv61/src/port $< $(RULES61) -pthread -lm -o $@

test_low_arena_concurrent: ../tests/test_low_arena_concurrent.c ../vendor/openevv61/src/port/evv_arena.c
	$(CC) $(CFLAGS) $(SECTIONS) -DEVV_ARENA=1 -I../vendor/openevv61/src/port $^ -pthread -Wl,--gc-sections -o $@

test_win32_task_start: ../tests/test_win32_task_start.c ../tests/win32_task_mock/windows.h ../vendor/openevv61/src/port/port_win32.c
	$(CC) $(CFLAGS) $(SECTIONS) -fsanitize=address -I../tests/win32_task_mock -I../vendor/openevv61/src/port ../vendor/openevv61/src/port/port_win32.c ../tests/test_win32_task_start.c -Wl,--gc-sections -o $@

test_provider_licence_start: ../tests/test_provider_licence_start.c ../vendor/openevv61/src/eci/api/eci_dllobj.c
	$(CC) $(CFLAGS) -Wno-attributes $(SECTIONS) -I../vendor/openevv61/src/port -I../vendor/openevv61/src/eci/synth -I../vendor/openevv61/src/eci/queue -I../vendor/openevv61/src/eci/util -I../vendor/openevv61/src/eci/lang -I../vendor/openevv61/src/eci/api -I../vendor/openevv61/src/delta $^ -pthread -Wl,--gc-sections -o $@

test_reloq_german_8k_sibilant: ../tests/test_reloq_german_8k_sibilant.c $(OBJECTS) $(RULES61)
	$(CC) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) -I../vendor/openevv61/include $< $(OBJECTS) $(RULES61) -pthread -Wl,--gc-sections -lm -o $@

eci_german_8k_sibilant_probe.exe: ../tests/test_reloq_german_8k_sibilant.c ../src/reloq_german_lexicon.c ../src/reloq_german_spr.c reloq_eci_fixed_math.c $(RULES61_WIN)
	$(WINDOWS_CC) $(filter-out -Werror,$(WINDOWS_CFLAGS)) $(PROVIDER_LINK) $(SECTIONS) -I../include -I../vendor/openevv61/include $^ $(WINDOWS_LDFLAGS) -Wl,--gc-sections -lm -o $@

test_reloq_native_rules: ../tests/test_reloq_native_rules.c $(OBJECTS) $(RULES61)
	$(CC) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) -I../vendor/openevv61/include $< $(OBJECTS) $(RULES61) -pthread -Wl,--gc-sections -lm -o $@

test_reloq_wpm_native: ../tests/test_reloq_wpm_native.c $(OBJECTS) $(RULES61)
	$(CC) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) -I../include $< $(OBJECTS) $(RULES61) -pthread -Wl,--gc-sections -lm -o $@

test_wpm_arithmetic: ../tests/test_wpm_arithmetic.c ../vendor/openevv61/src/reloq61_duration_math.h
	$(CC) $(CFLAGS) -I../vendor/openevv61/src $< -o $@

test_eci_stream_time: ../tests/test_eci_stream_time.c ../vendor/openevv61/src/eci/bridge/eci_stmarray.c ../vendor/openevv61/src/eci/queue/eci_tvqueue.c
	$(CC) -O2 -std=gnu11 -Wno-attributes -ffunction-sections -fdata-sections -I../vendor/openevv61/include -I../vendor/openevv61/src $(addprefix -I,$(wildcard ../vendor/openevv61/src/*/ ../vendor/openevv61/src/*/*/)) $^ -Wl,--gc-sections -o $@

eci_native_rules_probe.exe: ../tests/test_reloq_native_rules.c ../src/reloq_german_lexicon.c ../src/reloq_german_spr.c reloq_eci_fixed_math.c $(RULES61_WIN)
	$(WINDOWS_CC) $(filter-out -Werror,$(WINDOWS_CFLAGS)) $(PROVIDER_LINK) $(SECTIONS) -I../include -I../vendor/openevv61/include $^ $(WINDOWS_LDFLAGS) -Wl,--gc-sections -lm -o $@

eci_rate_dispatch_probe.exe: ../tests/test_reloq_rate_dispatch.c ../src/reloq_rate_transfer.c $(HEADERS)
	$(WINDOWS_CC) $(WINDOWS_CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $< $(WINDOWS_LDFLAGS) -Wl,--gc-sections -lm -o $@

test_reloq_rate_dispatch: ../tests/test_reloq_rate_dispatch.c ../src/reloq_rate_transfer.c $(HEADERS)
	$(CC) $(CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $< -Wl,--gc-sections -lm -o $@

test_reloq_presence: ../tests/test_reloq_presence.c ../src/reloq_rate_transfer.c ../src/reloq_core.c ../src/reloq_noise_profile.c $(HEADERS)
	$(CC) $(CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $< ../src/reloq_rate_transfer.c ../src/reloq_core.c ../src/reloq_noise_profile.c -Wl,--gc-sections -lm -o $@

test_reloq_classic_voice: ../tests/test_reloq_classic_voice.c ../src/reloq_rate_transfer.c $(HEADERS)
	$(CC) $(CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $< -Wl,--gc-sections -lm -o $@

test_reloq_classic_source: ../tests/test_reloq_classic_source.c ../src/reloq_core.c ../src/reloq_rate_transfer.c ../src/reloq_noise_profile.c $(HEADERS)
	$(CC) $(CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $< ../src/reloq_rate_transfer.c ../src/reloq_noise_profile.c -Wl,--gc-sections -lm -o $@

eci_classic_source_probe.exe: ../tests/test_reloq_classic_source.c ../src/reloq_core.c ../src/reloq_rate_transfer.c ../src/reloq_noise_profile.c $(HEADERS)
	$(WINDOWS_CC) $(WINDOWS_CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $< ../src/reloq_rate_transfer.c ../src/reloq_noise_profile.c $(WINDOWS_LDFLAGS) -Wl,--gc-sections -lm -o $@

test_reloq_classic_frame: ../tests/test_reloq_classic_frame.c build/posix/reloq_core.o build/posix/reloq_rate_transfer.o build/posix/reloq_noise_profile.o build/posix/reloq_frame_adapter.o build/posix/reloq_german_voice_defaults.o build/posix/reloq_voice_controls.o
	$(CC) $(CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $^ -Wl,--gc-sections -lm -o $@

test_reloq_classic_noise: ../tests/test_reloq_classic_noise.c ../src/reloq_rate_transfer.c $(HEADERS) build/posix/reloq_core.o build/posix/reloq_noise_profile.o
	$(CC) $(CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $< build/posix/reloq_core.o build/posix/reloq_noise_profile.o -Wl,--gc-sections -lm -o $@

build/posix/reloq_session_float_diagnostic.o: ../tools/reloq_session_float_diagnostic.c ../src/reloq_session.c $(HEADERS)
	$(CC) $(CPPFLAGS) $(CFLAGS) -fPIC -fvisibility=hidden -I../include -c $< -o $@

libreloq_eci_float_diagnostic.so: $(OBJECTS) build/posix/reloq_session_float_diagnostic.o $(RULES61)
	$(CC) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) -shared $(filter-out build/posix/reloq_session.o,$(OBJECTS)) build/posix/reloq_session_float_diagnostic.o $(RULES61) -pthread -Wl,--gc-sections,--no-undefined -lm -o $@

test_reloq_session: ../tests/test_reloq_session.c build/posix/reloq_session.o build/posix/reloq_core.o build/posix/reloq_rate_transfer.o build/posix/reloq_noise_profile.o
	$(CC) $(CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $^ -Wl,--gc-sections -lm -o $@

test_reloq_text_peaks: ../tests/test_reloq_text_peaks.c ../src/reloq_session.c $(HEADERS) build/posix/reloq_core.o build/posix/reloq_rate_transfer.o build/posix/reloq_noise_profile.o
	$(CC) $(CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $< build/posix/reloq_core.o build/posix/reloq_rate_transfer.o build/posix/reloq_noise_profile.o -Wl,--gc-sections -lm -o $@

test_reloq_hearing_profiles: ../tests/test_reloq_hearing_profiles.c build/posix/reloq_session.o build/posix/reloq_core.o build/posix/reloq_rate_transfer.o build/posix/reloq_noise_profile.o
	$(CC) $(CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $^ -Wl,--gc-sections -lm -o $@

test_reloq_classic_body: ../tests/test_reloq_classic_body.c ../src/reloq_session.c $(HEADERS) build/posix/reloq_core.o build/posix/reloq_rate_transfer.o build/posix/reloq_noise_profile.o build/posix/reloq_frame_adapter.o build/posix/reloq_german_voice_defaults.o build/posix/reloq_voice_controls.o
	$(CC) $(CFLAGS) $(SECTIONS) -ffp-contract=off -I../include $< build/posix/reloq_core.o build/posix/reloq_rate_transfer.o build/posix/reloq_noise_profile.o build/posix/reloq_frame_adapter.o build/posix/reloq_german_voice_defaults.o build/posix/reloq_voice_controls.o -Wl,--gc-sections -lm -o $@

build/posix/test_eci_contour_transfer: ../tests/eci_contour_transfer.c libreloq_eci.so
	$(CC) $(CPPFLAGS) $(CFLAGS) -I../include $< ./libreloq_eci.so -o $@

test: build/posix/test_eci_contour_transfer test_reloq_eci test_reloq_german_context test_reloq_german_cancel test_reloq_hash_delete test_reloq_rate_dispatch test_reloq_silence_cut test_reloq_classic_source libreloq_eci.so
	./test_reloq_eci
	./build/posix/test_eci_contour_transfer
	./test_reloq_german_context
	./test_reloq_german_cancel
	./test_reloq_hash_delete
	./test_reloq_rate_dispatch
	./test_reloq_silence_cut
	./test_reloq_classic_source
	python3 test_public_abi.py libreloq_eci.so --header ../include/reloq_eci.h
	python3 ../nvda/test_eci_standard_api.py --library libreloq_eci.so
	python3 ../nvda/test_eci_extended_standard_api.py --library libreloq_eci.so
	python3 ../nvda/test_eci_pitch_hz.py --library libreloq_eci.so
	python3 ../addon/test_speech_tags.py
	python3 ../nvda/test_eci_contract_api.py --library libreloq_eci.so
	python3 ../nvda/test_eci_phonemes_pause.py --library libreloq_eci.so
	python3 ../nvda/test_eci_german_tag_context.py --library libreloq_eci.so
	python3 test_diagnostics.py libreloq_eci.so
	python3 -B ../tools/update_chinese_traditional.py --check
	python3 -B ../tools/test_native_text_input.py
	python3 -B ../nvda/test_eci_text_input_native.py
	python3 -B ../nvda/test_eci_analysis_options.py
	python3 -B ../tools/german_generic_eci_regression.py --native-eci libreloq_eci.so --quiet
	python3 -B ../nvda/test_eci_numeric_native.py
	python3 -B ../nvda/test_eci_catalan_native.py
	python3 -B ../nvda/test_eci_email_native.py
	python3 -B ../nvda/test_eci_letters_native.py
	python3 -B ../nvda/test_eci_tags_native.py
	python3 -B ../nvda/test_eci_pause_modes_native.py
	python3 -B ../nvda/test_eci_pause_release_native.py
	python3 -B ../nvda/test_eci_voice_models_native.py
	python3 -B ../nvda/test_eci_sample_rates_native.py
	python3 -B ../nvda/test_eci_sample_rates_transport.py
	python3 -B ../nvda/test_eci_transport.py
	python3 -B ../nvda/test_eci_dictionary_transport.py
	python3 -B ../nvda/test_eci_analysis_cancel.py
	python3 -B ../nvda/test_eci_playback_queue.py
	python3 -B ../nvda/test_eci_player_watchdog.py
	python3 -B ../nvda/test_eci_english_native.py
	python3 -B ../nvda/test_eci_additional_languages_native.py
	python3 -B ../nvda/test_eci_western_pauses_native.py
	python3 -B ../nvda/test_eci_finnish_letters_native.py
	python3 -B ../nvda/test_eci_asian_greek_native.py
	python3 -B ../nvda/test_eci_chinese_pause_melody.py --library libreloq_eci.so
	python3 -B ../nvda/test_eci_korean_pause_boundary.py --library libreloq_eci.so

check-windows-toolchain:
	@command -v $(WINDOWS_CC) >/dev/null 2>&1 || { echo "missing Windows compiler: $(WINDOWS_CC)" >&2; exit 1; }
	@command -v $(WINDOWS_OBJDUMP) >/dev/null 2>&1 || { echo "missing PE inspection tool: $(WINDOWS_OBJDUMP)" >&2; exit 1; }

$(WINDOWS_OUTPUT): $(SOURCE) $(HEADERS) ../src/reloq_glottal_profiles.inc ../src/reloq_german_root_roles.inc ../src/reloq_german_weak_verb_roles.inc ../src/reloq_german_inflection_roles.inc ../src/reloq_german_glottal_lexicon.inc ../src/reloq_german_number_names.inc ../src/reloq_german_date_names.inc ../src/reloq_german_ie_roles.inc ../src/reloq_german_root_stress_roles.inc ../src/reloq_german_phrase_metadata.inc | check-windows-toolchain
	$(WINDOWS_CC) $(filter-out -Werror,$(WINDOWS_CFLAGS)) $(PROVIDER_LINK) -shared $(WINDOWS_OBJECTS) $(RULES61_WIN) -static-libgcc -lm $(WINDOWS_LDFLAGS) $(if $(filter x86,$(WINDOWS_ARCH)),-Wl$(comma)--kill-at) -Wl,--gc-sections -Wl,--no-undefined -Wl,--out-implib,$(WINDOWS_BUILD)/libeci.dll.a -o $@

comma := ,
$(WINDOWS_OUTPUT): $(WINDOWS_OBJECTS)

eci_windows_x64_abi_probe.exe: ../reference-apple/eci_windows_x64_abi_probe.c | check-windows-toolchain
	$(WINDOWS_CC) $(CPPFLAGS) $(WINDOWS_CFLAGS) $< -static-libgcc -o $@

eci_windows_x64_runtime_smoke.exe: eci_windows_x64_runtime_smoke.c ../include/reloq_eci.h | check-windows-toolchain
	$(WINDOWS_CC) $(CPPFLAGS) $(WINDOWS_CFLAGS) -I../include $< -static-libgcc -o $@

windows-x64: eci.dll eci_windows_x64_abi_probe.exe eci_windows_x64_runtime_smoke.exe
	python3 verify_pe_exports.py eci.dll --objdump $(WINDOWS_OBJDUMP) --header ../include/reloq_eci.h

# Use a separate object/archive/output tree with the i686 toolchain. SSE2
# keeps scalar arithmetic at the same precision as x64 and Android.
.PHONY: windows-x86 windows-abi
windows-x86:
	$(MAKE) $(MFLAGS) WINDOWS_ARCH=x86 WINDOWS_BUILD=build/windows-x86 WINDOWS_OUTPUT=eci-x86.dll WINDOWS_RULE_BUILD=build/windows-x86-release WINDOWS_CFLAGS='$(WINDOWS_CFLAGS) -msse2 -mfpmath=sse' PROVIDER_OPT='$(PROVIDER_OPT) -msse2 -mfpmath=sse' PROVIDER_RULE_OPT='$(PROVIDER_RULE_OPT) -msse2 -mfpmath=sse' windows-abi
windows-abi: $(WINDOWS_OUTPUT)
	python3 verify_pe_exports.py $(WINDOWS_OUTPUT) --arch $(WINDOWS_ARCH) --objdump $(WINDOWS_OBJDUMP) --header ../include/reloq_eci.h

# Linux: Speech Dispatcher output module (speechd/reloq.c), linked with the
# same engine objects as libreloq_eci.so. It hands its audio back to the
# server. The BSD-licensed Speech Dispatcher 0.12.1 module helper is built
# into the executable because 0.11 distributions do not ship it as a library.
# speechd/spd_audio.h stands in for a header Speech Dispatcher does not install.
SPEECHD_CFLAGS ?= $(or $(shell pkg-config --cflags speech-dispatcher 2>/dev/null),-I/usr/include/speech-dispatcher)
SPEECHD_HELPERS := $(addprefix build/posix/speechd_,$(addsuffix .o,module_main module_readline module_process))
PREFIX ?= /usr/local
LIBDIR ?= $(PREFIX)/lib
INCLUDEDIR ?= $(PREFIX)/include
DATADIR ?= $(PREFIX)/share
SPEECHD_MODULEDIR ?= $(or $(shell pkg-config --variable=modulebindir speech-dispatcher 2>/dev/null),$(LIBDIR)/speech-dispatcher-modules)
SPEECHD_CONFDIR ?= /etc/speech-dispatcher/modules
USER_MODULEDIR ?= $(HOME)/.local/libexec/speech-dispatcher-modules
USER_CONFDIR ?= $(or $(XDG_CONFIG_HOME),$(HOME)/.config)/speech-dispatcher/modules
USER_BINDIR ?= $(HOME)/.local/bin

build/posix/speechd_reloq.o: ../speechd/reloq.c ../speechd/spd_audio.h ../include/reloq_ssml.h ../vendor/speechd-module/spd_module_main.h ../include/reloq_eci.h
	@mkdir -p $(dir $@)
	$(CC) $(CPPFLAGS) $(CFLAGS) -I../include -I../speechd -I../vendor/speechd-module $(SPEECHD_CFLAGS) -c $< -o $@
build/posix/speechd_module_%.o: ../vendor/speechd-module/module_%.c ../vendor/speechd-module/spd_module_main.h ../speechd/spd_audio.h
	@mkdir -p $(dir $@)
	$(CC) $(CPPFLAGS) $(filter-out -std=c11 -Werror -pedantic,$(CFLAGS)) -std=gnu11 -I../speechd -I../vendor/speechd-module $(SPEECHD_CFLAGS) -c $< -o $@
sd_reloq: build/posix/speechd_reloq.o $(SPEECHD_HELPERS) $(OBJECTS) $(RULES61) Makefile
	$(CC) $(filter-out -Werror,$(CFLAGS)) $(PROVIDER_LINK) build/posix/speechd_reloq.o $(SPEECHD_HELPERS) $(OBJECTS) $(RULES61) -pthread -Wl,--gc-sections,--as-needed -lm -o $@

.PHONY: speechd speechd-test speechd-install speechd-install-user install-lib
speechd: sd_reloq
speechd-test: sd_reloq libreloq_eci.so
	python3 -B ../speechd/test_speechd.py ./sd_reloq ../speechd/reloq.conf --library ./libreloq_eci.so

# Writes into Speech Dispatcher's own directories, where the server finds the
# module by itself. An edited reloq.conf is never replaced.
speechd-install: sd_reloq
	install -D -m 755 sd_reloq $(DESTDIR)$(SPEECHD_MODULEDIR)/sd_reloq
	test -e $(DESTDIR)$(SPEECHD_CONFDIR)/reloq.conf || install -D -m 644 ../speechd/reloq.conf $(DESTDIR)$(SPEECHD_CONFDIR)/reloq.conf
	install -D -m 755 ../speechd/reloq-speechd-enable $(DESTDIR)$(PREFIX)/bin/reloq-speechd-enable
	install -D -m 755 ../linux/reloq-dictionaries-update $(DESTDIR)$(PREFIX)/bin/reloq-dictionaries-update
	install -D -m 644 ../nvda/_reloq_dictionaries.py $(DESTDIR)$(PREFIX)/bin/_reloq_dictionaries.py
	install -D -m 644 ../data/community/manifest.json $(DESTDIR)$(PREFIX)/bin/reloq-dictionaries-bundled.json
	install -D -m 644 ../linux/community-2.3.0.json $(DESTDIR)$(PREFIX)/bin/reloq-dictionaries-2.3.0.json

# Without root. Speech Dispatcher only discovers modules in its system
# directory, so reloq-speechd-enable registers this one in the user's
# speechd.conf, keeping the other installed modules registered as well.
speechd-install-user: sd_reloq
	install -D -m 755 sd_reloq $(USER_MODULEDIR)/sd_reloq
	test -e $(USER_CONFDIR)/reloq.conf || install -D -m 644 ../speechd/reloq.conf $(USER_CONFDIR)/reloq.conf
	install -D -m 755 ../linux/reloq-dictionaries-update $(USER_BINDIR)/reloq-dictionaries-update
	install -D -m 644 ../nvda/_reloq_dictionaries.py $(USER_BINDIR)/_reloq_dictionaries.py
	install -D -m 644 ../data/community/manifest.json $(USER_BINDIR)/reloq-dictionaries-bundled.json
	install -D -m 644 ../linux/community-2.3.0.json $(USER_BINDIR)/reloq-dictionaries-2.3.0.json
	../speechd/reloq-speechd-enable --module $(USER_MODULEDIR)/sd_reloq --module-config $(USER_CONFDIR)/reloq.conf

# The ECI library and its header for other Linux programs.
install-lib: libreloq_eci.so
	install -D -m 755 libreloq_eci.so $(DESTDIR)$(LIBDIR)/libreloq_eci.so
	install -D -m 644 ../include/reloq_eci.h $(DESTDIR)$(INCLUDEDIR)/reloq-c/reloq_eci.h
	install -D -m 644 ../include/eci.h $(DESTDIR)$(INCLUDEDIR)/reloq-c/eci.h

clean:
	rm -f sd_reloq
	rm -f libreloq_eci.so test_reloq_eci test_reloq_german_context test_reloq_german_cancel test_reloq_hash_delete test_reloq_rate_dispatch test_reloq_silence_cut eci.dll libeci.dll.a eci_windows_x64_abi_probe.exe eci_windows_x64_runtime_smoke.exe
	rm -rf build
.DELETE_ON_ERROR:
