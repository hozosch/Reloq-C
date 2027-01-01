#ifndef RELOQ61_H
#define RELOQ61_H
#include <stddef.h>
#include <stdint.h>
/* Adjacent sparse endpoints. Evaluate val_l + (at-at_l)*(val_r-val_l) /
 * (at_r-at_l) in single precision, then truncate the complete value. */
struct reloq61_curve { int32_t at_l, val_l, at_r, val_r; };
/* Private German AF endpoint metadata. The ordinary value is recovered before
 * interpolation; a male model uses the same curve with marked ends 2 dB down. */
#define RELOQ61_DE_AF_MARK 1000
#define RELOQ61_DE_AF_FRAME 10000
#define RELOQ61_DE_AF_PACK 512
typedef int (*reloq61_span_sink)(void *,int32_t from,int32_t to,
    const struct reloq61_curve curves[62],int32_t volume);
/* Public indices can remain metadata when native queue tokens would alter
 * the language's own lexical segmentation. Pitch marks remain acoustic. */
#define RELOQ61_SOURCE_INDEX_ONLY (-2)
struct reloq61_mark { size_t offset; int32_t index, pitch; };
typedef int (*reloq61_frame_sink)(void *, const int32_t frame[62], int32_t volume);
typedef void (*reloq61_index_sink)(void *, int32_t index, int64_t tick);
/* Stress and the position of the principal accent in the phrase.
 * Word, syllable and within-word roles use the five shared stages. */
struct reloq61_accent {
    int16_t stress,word,syllable,within_word;
    int16_t level,effective; /* Lexical and context-adjusted word strength. */
};
/* French plans an initial accent independently of the main word tone.
 * Keep the native punctuation-dependent target of the nuclear word. */
enum reloq61_french_target {
    RELOQ61_FR_RISE=1, RELOQ61_FR_INITIAL=2, RELOQ61_FR_NUCLEAR=4
};
/* Only the private planner gets these words. Its phrase analysis
 * needs all their weights before it selects a nuclear word. */
struct reloq61_guide {
    const struct reloq61_accent *(*accent)(void *);
    const int16_t *levels;
    unsigned words;
    int source_language;
    const char *english_score; /* Private English carrier for Mandarin. */
    const uint8_t *french_targets; /* Per word, only for a French guide. */
};
/* Shape of the audible part of a consonant cluster after a closure. */
enum reloq61_onset_tail { RELOQ61_NO_TAIL, RELOQ61_VOICED_TAIL, RELOQ61_RHOTIC_TAIL };
struct reloq61_beat {
    int64_t ticks;
    int from,to;
    int nucleus_from,nucleus_to; /* Offsets in ms from syllable onset. */
    int initial,word,final,mark,inflection,repetitions; /* ASCII mark, independent of local label order. */
    struct reloq61_accent accent;
    enum reloq61_onset_tail onset_tail;
    int pitch_from,pitch_to; /* Acoustic timing offsets in ms. */
};
struct reloq61_request {
    int language, annotations, phonemes_only;
    int voice[8];
    const char *text;
    const struct reloq61_mark *marks;
    size_t mark_count;
    reloq61_frame_sink frame;
    reloq61_index_sink index;
    void *context;
    char *phonemes;
    size_t phonemes_capacity;
    /* Optional compact 1-ms runs; frame remains the general fallback. */
    reloq61_span_sink span;
    /* Acoustic rule profile, independent of the host's PCM clock. Zero is
     * the established 11025-Hz profile; 8000 selects the narrow-band model. */
    int sample_rate;
    /* Physical host clock for independently requested source balancing;
     * it does not select a different original acoustic-rule profile. */
    int output_rate;
    /* Public phoneme output keeps native queue/index callbacks. */
    int phoneme_indices;
    /* Word-scoped controls with their actual acoustic tick and source
     * ordinal. Lexical lookahead callbacks are not playback boundaries. */
    const struct reloq61_mark *controls;
    size_t control_count;
    void (*control)(void *,int,int,int64_t,size_t);
    int german_affricate_markers;
    /* Preserve native CJK word scheduling for explicit 1--4 WPM tags. */
    int cjk_slow_wpm;
    int cjk_has_wpm;
    /* Optional metrical observations. No text, phones or dictionary data
     * need to cross the boundary to a different melody planner. */
    void (*syllable)(void *,const struct reloq61_beat *);
    void *syllable_context;
    /* Only the private contour planner borrows the reader's accent roles. */
    const struct reloq61_guide *guide;
};
/* Lossless German onset facts collected during the existing phoneme pass.
 * The caller owns this scoped sink; no word or synthesis result is retained. */
struct reloq61_german_word_facts { uint64_t glottal_syllables; unsigned syllables; unsigned char phrase_before; };
struct reloq61_german_phrase {int32_t next_word;unsigned char type;};
struct reloq61_german_capture {
    struct reloq61_german_word_facts *words;
    size_t count,capacity;
    int overflow;
    struct reloq61_german_phrase *phrases;
    size_t phrase_count,phrase_capacity;
    int phrases_sorted;
};
struct reloq61_german_capture *reloq61_german_capture_scope(struct reloq61_german_capture *);
void reloq61_german_word_begin(void *,int32_t);
void reloq61_german_predicted_phrase(void *,int32_t,unsigned);
void reloq61_german_syllable_begin(void);
/* Owner-thread analysis controls, inherited by nested language analyzers.
 * Scope/restore brackets one transaction; no utterance result is retained. */
struct reloq61_text_options {int dictionary_disabled, phrase_prediction, original_questions;};
struct reloq61_text_options reloq61_text_options_current(void);
struct reloq61_text_options reloq61_text_options_scope(struct reloq61_text_options);
/* Scoped admission of automatic community dictionary replacements. The
 * callback returns 1 to skip or 2 to write the unambiguous state name. */
struct reloq61_dictionary_filter {
    int (*skip)(void *,const char *,const char *,const char *,int);
    void *context;
};
struct reloq61_dictionary_filter reloq61_dictionary_filter_scope(struct reloq61_dictionary_filter);
int reloq61_pitch_smoothing_scope(int enabled);
int reloq61_pitch_declination_scope(int percent);
/* Per-synthesis German /Ej/ glide tuning; scope/restore protects nested engines. */
struct reloq61_glide_options {int opening,backness,softness;};
struct reloq61_glide_options reloq61_glide_options_current(void);
struct reloq61_glide_options reloq61_glide_options_scope(struct reloq61_glide_options);
struct reloq61_result { int unsupported, error; size_t frames, phonemes_length; int64_t ticks; };
/* CP1252 input; synchronous and independent of the host audio device.
 * 0 success, 1 unsupported plan (discard all results), -1 failure. */
int reloq61_generate(const struct reloq61_request *, struct reloq61_result *);
/* Phoneme-only output in native callback chunks, including embedded NUL
 * separators. The fixed output buffer is unused. A nonzero sink result
 * aborts the request; no output is retained after the call. */
typedef int (*reloq61_phoneme_sink)(void *,const char *,size_t);
int reloq61_generate_phonemes(const struct reloq61_request *,struct reloq61_result *,
    reloq61_phoneme_sink,void *);
/* Owner-thread cancellation while native text rules run before their first
 * output callback. Scope/restore also supports nested language analysis. */
struct reloq61_cancel_check {int (*check)(void *);void *context;};
struct reloq61_cancel_check reloq61_cancel_scope(struct reloq61_cancel_check);
int reloq61_cancel_requested(void);
/* Optional owner-scoped worker state; no speech-result reuse. The ECI owner serializes requests,
 * restores the preceding scope after each utterance, and destroys the worker
 * after all callbacks and cancellation have joined. No process-global engine. */
void *reloq61_worker_new(int language);
int reloq61_worker_dictionary_files(void *,const char *const files[4]);
int reloq61_worker_dictionary_data(void *,const unsigned char *const data[4],const size_t sizes[4]);
void reloq61_worker_free(void *);
void *reloq61_worker_scope(void *);
/* Enter the owner's private melody planner. Restore with worker_scope. */
void *reloq61_worker_contour_scope(int language);
/* Bounded private carrier patterns. Entries are owned by this reader and
 * contain no input words, source timestamps, callbacks or speech samples. */
struct reloq61_carriers {void *slot[64];size_t bytes;};
struct reloq61_carriers *reloq61_worker_carriers(void);
int reloq61_pitch_declination_percent(void);
int reloq61_pitch_smoothing_enabled(void);
int reloq61_worker_dictionary(void *,const char *);
/* Borrow the native volume set of a warmed, owner-scoped dictionary worker. */
void *reloq61_worker_dictionary_handle(void *);
size_t reloq61_dictionary_match(const unsigned char *,size_t);
int reloq61_dictionary_exact(const unsigned char *,size_t);
const char *reloq61_dictionary_main_text(const unsigned char *,size_t);
int reloq61_dictionary_text_scope(int);
uint64_t reloq61_dictionary_hits(void);
int reloq61_labiodental_gain(void *state);
int reloq61_language_supported(int language);
#endif
