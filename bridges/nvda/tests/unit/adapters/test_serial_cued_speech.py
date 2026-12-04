# Unit tests for adapters/serial_cued_speech.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import pytest
from fakes.cue_output import FakeCueOutput
from fakes.log import FakeLog
from nvdaMcpBridge.adapters.ports.cue_output import SpeechEnd
from nvdaMcpBridge.adapters.ports.cued_speech import Cue
from nvdaMcpBridge.adapters.serial_cued_speech import SerialCuedSpeech

_REMOTE = Cue(("Remote connection from 192.168.1.20",), hz=523, ms=120, gap_ms=200)
_PERSONA = Cue(("MCP session open, as user",), hz=440, second_hz=660, ms=180, gap_ms=300)
_QUESTION = Cue(
	("Is the menu open?", " ", "Press NVDA control shift a when you are done."), hz=440, ms=100, gap_ms=160
)


def _bound_ms(cue: Cue) -> int:
	return cue.gap_ms * 2 + 5000 + 100 * sum(len(word) for word in cue.words)


@pytest.fixture
def output() -> FakeCueOutput:
	return FakeCueOutput()


@pytest.fixture
def log() -> FakeLog:
	return FakeLog()


@pytest.fixture
def cued(output: FakeCueOutput, log: FakeLog) -> SerialCuedSpeech:
	return SerialCuedSpeech(output, log)


def test_a_cue_beeps_then_beeps_again_after_the_gap_then_speaks_after_two(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_PERSONA)
	output.advance(600)

	assert output.events == [(0, "beep 440"), (300, "beep 660"), (600, "say MCP session open, as user")]


def test_without_a_second_pitch_the_first_repeats(cued: SerialCuedSpeech, output: FakeCueOutput) -> None:
	cued.play(_REMOTE)
	output.advance(400)

	assert output.events[:2] == [(0, "beep 523"), (200, "beep 523")]


def test_the_next_cue_waits_until_the_previous_has_been_spoken(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	cued.play(_QUESTION)
	output.advance(3000)

	assert output.events == [
		(0, "beep 523"),
		(200, "beep 523"),
		(400, "say Remote connection from 192.168.1.20"),
	]

	output.finish_speaking()
	output.advance(320)

	assert output.events[3:] == [
		(3000, "beep 440"),
		(3160, "beep 440"),
		(3320, "say Is the menu open? Press NVDA control shift a when you are done."),
	]


def test_cues_triggered_together_are_spoken_in_the_order_triggered_whatever_their_gaps(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	cued.play(_PERSONA)
	cued.play(_QUESTION)
	for _ in range(3):
		output.advance(1000)
		output.finish_speaking()

	assert output.said() == [
		"say Remote connection from 192.168.1.20",
		"say MCP session open, as user",
		"say Is the menu open? Press NVDA control shift a when you are done.",
	]
	beeps_before_first_words = [event for at, event in output.events if at < 400 and event.startswith("beep")]
	assert beeps_before_first_words == ["beep 523", "beep 523"]


def test_a_signal_during_the_beeps_does_not_end_the_cue(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	cued.play(_QUESTION)
	output.advance(100)
	output.finish_speaking()
	output.advance(400)

	assert output.said() == ["say Remote connection from 192.168.1.20"]
	assert output.events[-1][0] == 400


def test_the_bound_releases_a_queue_the_synth_never_releases(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	cued.play(_QUESTION)
	output.advance(_bound_ms(_REMOTE) - 1)

	assert output.said() == ["say Remote connection from 192.168.1.20"]

	output.advance(1)

	assert output.events[-1] == (_bound_ms(_REMOTE), "beep 440")
	assert output.watcher is None


def test_the_bound_grows_with_the_words(cued: SerialCuedSpeech, output: FakeCueOutput) -> None:
	long_question = Cue(("x" * 300,), hz=440, ms=100, gap_ms=160)
	cued.play(long_question)
	cued.play(_REMOTE)
	output.advance(_bound_ms(_REMOTE))

	assert len(output.said()) == 1

	output.advance(_bound_ms(long_question) - _bound_ms(_REMOTE))

	assert output.events[-1] == (_bound_ms(long_question), "beep 523")


def test_with_no_synth_the_next_cue_starts_when_the_words_would_have_been_spoken() -> None:
	output = FakeCueOutput(has_synth=False)
	cued = SerialCuedSpeech(output, FakeLog())
	cued.play(_REMOTE)
	cued.play(_QUESTION)
	output.advance(400)

	assert output.events == [(0, "beep 523"), (200, "beep 523"), (400, "beep 440")]


def test_a_late_signal_for_an_ended_cue_does_not_end_the_next(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	cued.play(_QUESTION)
	cued.play(_PERSONA)
	output.advance(_bound_ms(_REMOTE) + 320)
	late_signal_for_remote = output.watchers_given[0]

	late_signal_for_remote(SpeechEnd.FINISHED)
	output.advance(10)

	assert output.said() == [
		"say Remote connection from 192.168.1.20",
		"say Is the menu open? Press NVDA control shift a when you are done.",
	]
	assert output.watcher is not None


def test_a_cue_played_once_the_queue_has_drained_starts_at_once(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	output.advance(400)
	output.finish_speaking()
	output.advance(5000)
	cued.play(_QUESTION)

	assert output.events[-1] == (5400, "beep 440")


def test_nothing_is_watched_or_pending_before_any_cue(output: FakeCueOutput) -> None:
	SerialCuedSpeech(output, FakeLog())

	assert output.watcher is None
	assert output.pending_timers() == 0


def test_nothing_is_watched_while_the_cue_beeps(cued: SerialCuedSpeech, output: FakeCueOutput) -> None:
	cued.play(_REMOTE)
	output.advance(399)

	assert output.watcher is None

	output.advance(1)

	assert output.watcher is not None


def test_an_empty_queue_leaves_nothing_watched_and_no_timer_pending(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	cued.play(_QUESTION)
	output.advance(400)
	output.finish_speaking()
	output.advance(320)
	output.finish_speaking()

	assert output.watcher is None
	assert output.pending_timers() == 0


def test_a_queue_released_by_the_bound_leaves_nothing_watched(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	output.advance(_bound_ms(_REMOTE))

	assert output.watcher is None
	assert output.pending_timers() == 0


_END_PAIR = Cue((), hz=660, second_hz=440, ms=180, gap_ms=300)


def test_a_cue_with_no_words_beeps_twice_and_ends_when_its_second_beep_has_finished(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_END_PAIR)
	cued.play(_REMOTE)
	output.advance(479)

	assert output.events == [(0, "beep 660"), (300, "beep 440")]

	output.advance(1)

	assert output.events[-1] == (480, "beep 523")


def test_a_cue_with_no_words_registers_no_watcher(cued: SerialCuedSpeech, output: FakeCueOutput) -> None:
	cued.play(_END_PAIR)
	output.advance(480)

	assert output.watchers_given == []
	assert output.said() == []
	assert output.pending_timers() == 0


def test_a_wordless_pair_and_a_spoken_cue_play_in_the_order_triggered(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	cued.play(_END_PAIR)
	output.advance(1000)

	assert [event for _, event in output.events] == [
		"beep 523",
		"beep 523",
		"say Remote connection from 192.168.1.20",
	]

	output.finish_speaking()
	output.advance(480)

	assert output.events[3:] == [(1000, "beep 660"), (1300, "beep 440")]


def test_close_drops_the_waiting_cues_and_stops_the_playing_one(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	cued.play(_QUESTION)
	output.advance(400)

	cued.close()
	output.advance(60_000)

	assert output.said() == ["say Remote connection from 192.168.1.20"]
	assert output.events[-1][0] == 400
	assert output.watcher is None
	assert output.pending_timers() == 0


def test_close_during_the_beeps_stops_the_second_beep_and_the_words(
	cued: SerialCuedSpeech, output: FakeCueOutput
) -> None:
	cued.play(_REMOTE)
	output.advance(100)

	cued.close()
	output.advance(60_000)

	assert output.events == [(0, "beep 523")]
	assert output.pending_timers() == 0


def test_close_on_an_idle_queue_does_nothing(cued: SerialCuedSpeech, output: FakeCueOutput) -> None:
	cued.close()

	assert output.events == []
	assert output.watcher is None


def test_the_log_says_what_each_cue_plays_and_that_the_synth_finished_it(
	cued: SerialCuedSpeech, output: FakeCueOutput, log: FakeLog
) -> None:
	cued.play(_PERSONA)
	output.advance(600)
	output.finish_speaking()

	assert log.infos == [
		"nvdaMcpBridge: cue 1 starts: 440/660 Hz, 'MCP session open, as user'",
		"nvdaMcpBridge: cue 1 speaks",
		"nvdaMcpBridge: cue 1 ended: the synth finished speaking",
	]


def test_the_log_names_the_cue_a_queued_one_waits_for(
	cued: SerialCuedSpeech, output: FakeCueOutput, log: FakeLog
) -> None:
	cued.play(_REMOTE)
	cued.play(_END_PAIR)
	output.advance(400)
	output.cancel_speech()
	output.advance(480)

	assert log.infos == [
		"nvdaMcpBridge: cue 1 starts: 523/523 Hz, 'Remote connection from 192.168.1.20'",
		"nvdaMcpBridge: cue 2 waits for cue 1: 660/440 Hz, no words",
		"nvdaMcpBridge: cue 1 speaks",
		"nvdaMcpBridge: cue 1 ended: speech was cancelled",
		"nvdaMcpBridge: cue 2 starts: 660/440 Hz, no words",
		"nvdaMcpBridge: cue 2 ended: its tones played",
	]


def test_the_log_says_when_the_time_limit_released_a_cue(
	cued: SerialCuedSpeech, output: FakeCueOutput, log: FakeLog
) -> None:
	cued.play(_REMOTE)
	output.advance(_bound_ms(_REMOTE))

	assert log.infos[-1] == f"nvdaMcpBridge: cue 1 ended: its time limit of {_bound_ms(_REMOTE)} ms passed"


def test_the_log_says_when_there_was_no_synth(log: FakeLog) -> None:
	output = FakeCueOutput(has_synth=False)
	SerialCuedSpeech(output, log).play(_REMOTE)
	output.advance(400)

	assert log.infos[-1] == "nvdaMcpBridge: cue 1 ended: there is no synth"


def test_the_log_says_what_close_dropped(cued: SerialCuedSpeech, output: FakeCueOutput, log: FakeLog) -> None:
	cued.play(_REMOTE)
	cued.play(_QUESTION)
	output.advance(400)
	cued.close()

	assert log.infos[-1] == "nvdaMcpBridge: cue 1 ended: the bridge closed, dropping 1 waiting"
