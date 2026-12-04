"""Audio preparation, brief cues and chapter-change playback."""

from types import SimpleNamespace

import pygame

from tidelight import audio


def test_echo_cue_has_three_separate_pulses() -> None:
    tone = audio.EFFECTS["echo"]
    samples = audio.effect_samples(tone)
    for pulse in tone.pulses:
        start = round(pulse * audio.RATE)
        tail = round((pulse + tone.duration) * audio.RATE)
        assert max(abs(sample) for sample in samples[start:tail]) > 1000
        assert not any(samples[tail:tail + 100])
    assert len(tone.pulses) == 3


def test_focus_and_page_cues_acknowledge_changes_once() -> None:
    tracker = audio.CueTracker()
    game = SimpleNamespace(mode="select", selection=0, story_index=0, audio_events=())
    assert tracker.events(game) == ()
    game.selection = 1
    assert tracker.events(game) == ("focus",)
    assert tracker.events(game) == ()
    game.mode = "log"
    game.audio_events = ("log", "log")
    assert tracker.events(game) == ("log",)
    game.story_index = 1
    game.audio_events = ()
    assert tracker.events(game) == ("page",)
    assert tracker.events(game) == ()


def test_audio_does_not_synthesize_during_play_and_mute_stops_both_channels(monkeypatch) -> None:
    pygame.mixer.quit()
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    try:
        player = audio.Audio()
        assert len(player._channels) == 2

        def unexpected(*args):
            raise AssertionError("PCM synthesized during gameplay")

        monkeypatch.setattr(audio, "effect_samples", unexpected)
        monkeypatch.setattr(audio, "score_samples", unexpected)
        game = SimpleNamespace(
            mode="play", selection=0, story_index=0, audio_events=("dash", "echo"),
            room=SimpleNamespace(chapter=1), progress=SimpleNamespace(muted=False),
        )
        player.tick(game)
        assert player._channels[0].get_busy()
        game.room.chapter = 2
        player.tick(game)
        assert player._channels[0].get_busy()
        assert player._channels[1].get_busy()
        game.progress.muted = True
        player.tick(game)
        assert not pygame.mixer.get_busy()
    finally:
        pygame.mixer.quit()
