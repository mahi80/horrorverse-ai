# Hindi-first multilingual production

## Product behavior

- **Primary production language:** Hindi (`hi` / BCP-47 `hi-IN`).
- **Default release audio:** Hindi.
- **Default subtitle track:** English, with Hindi subtitles also available.
- **Optional viewer choice:** Hindi or English audio, plus Hindi or English subtitles/closed captions.

The media packaging helper supports an MP4 with two selectable audio tracks
(Hindi marked as the default, English optional) and two selectable subtitle
tracks. Players that expose MP4 track selection can let viewers switch tracks.
On YouTube, upload the Hindi master and add English (and optionally Hindi)
caption tracks; alternate-language audio can be added where the channel/video
has access to YouTube multi-language audio. A local MP4 track switch is not
guaranteed in every social app/player, so separate language exports remain a
fallback for platforms that do not expose alternate tracks.

## Subtitle generation

Use `write_srt` to write UTF-8 SRT. Devanagari is preserved. Each cue has
start/end times in seconds and text. Cues must be non-empty, ordered, and
non-overlapping.

## Dual-audio packaging

`mux_bilingual_mp4` combines an already-rendered video, Hindi and English
audio files, and Hindi and English SRT files. It marks Hindi audio as default,
labels language metadata, and stores subtitles as MP4 `mov_text` tracks.
The helper does not translate, dub, or align dialogue automatically; the story
engine/TTS workflow must create and time-align both language versions first.

## Quality requirements for future story engine work

Keep a canonical Hindi screenplay, then create an English translation that
preserves character intent, horror timing, names, and culturally specific
references. Store both language scripts and per-cue timestamps. Generate Hindi
voice first; generate English voice from the approved translation. Human review
is required for translation, pronunciation, subtitle timing, and voice quality.
Never silently replace the approved Hindi script with a back-translation.
