// Mirrors Sources/VoiceOverBridgeDomain/Controllers/Commands/PressGesture.swift.

import Fakes
import ScreenReaderWire
import Testing

@testable import VoiceOverBridgeDomain

@Suite("PressGesture")
struct PressGestureTests {
	private let handler = PressGestureHandler()

	private func context(
		mode: CaptureMode = .live,
		liveness: FakeReaderLiveness = FakeReaderLiveness(),
		keys: FakeKeyPresser = FakeKeyPresser(),
		permissions: FakePermissionBroker = FakePermissionBroker(),
		transcript: FakeTranscript = FakeTranscript(),
		announcer: FakeAnnouncer = FakeAnnouncer(),
		readerModifier: FakeReaderModifierSetting = FakeReaderModifierSetting(),
		machine: FakeMachineDescriber = FakeMachineDescriber()
	) -> SessionContext {
		let context = SessionContext(
			clock: FakeClock(), transcript: transcript, attended: true, close: { _ in })
		context.mode = mode
		context.adapters = fakeAdapterSet(
			mode: mode, readerLiveness: liveness, keyPresser: keys,
			readerModifier: readerModifier, permissions: permissions, announcer: announcer,
			machineDescriber: machine)
		context.speech = SpeechBuffer(clock: FakeClock())
		return context
	}

	private func request(
		_ gestures: [String], graceMs: Int = 0, announce: String = ""
	) -> Request {
		Request(
			id: 1, cmd: Command.pressGesture.rawValue,
			params: [
				"gestures": .array(gestures.map { .string($0) }),
				"graceMs": .int(graceMs),
				"announce": .string(announce),
			])
	}

	@Test("the keys go out IN ORDER, which is half of what the command promises")
	func gesturesAreDispatchedInOrder() throws {
		let keys = FakeKeyPresser()
		let value = try handler.execute(context(keys: keys), request(["sr+m", "command+l"]))
		let result = try #require(value as? GestureResult)
		#expect(keys.describedPresses == ["control+option+m", "command+l"])
		#expect(result.pressed.map(\.gesture) == keys.describedPresses)
	}

	@Test("every gesture is recorded in the transcript BEFORE it is sent")
	func everyGestureIsTranscribed() throws {
		let transcript = FakeTranscript()
		let keys = FakeKeyPresser()
		keys.failures["command+l"] = KeyPressFailure("boom")
		_ = try? handler.execute(
			context(keys: keys, transcript: transcript), request(["sr+m", "command+l"]))
		#expect(transcript.gestures == ["control+option+m", "command+l"])
	}

	@Test("a press that fails aborts the REMAINDER of the batch")
	func aFailedPressAbortsTheRest() throws {
		let keys = FakeKeyPresser()
		keys.failures["command+ç"] = KeyPressFailure("no key produces that")
		#expect(throws: CommandError.self) {
			try handler.execute(context(keys: keys), request(["sr+m", "command+ç", "command+l"]))
		}
		#expect(keys.describedPresses == ["control+option+m", "command+ç"])
	}

	@Test("A COMMAND NAME IS REFUSED, AND THE REFUSAL NAMES THE ROUTE A PERSON TAKES")
	func aCommandNameIsRefused() throws {
		let keys = FakeKeyPresser()
		do {
			_ = try handler.execute(context(keys: keys), request(["go to desktop"]))
			Issue.record("expected 'go to desktop' to be refused")
		} catch let error as CommandError {
			#expect(error.description.contains("go to desktop"))
			#expect(error.description.contains("sr+m"))
			#expect(error.description.contains("Commands menu"))
		}
		#expect(keys.pressed.isEmpty)
	}

	@Test("an id this reader cannot take is refused BEFORE any of the batch is dispatched")
	func aRefusedIdStopsTheWholeBatch() throws {
		let keys = FakeKeyPresser()
		#expect(throws: CommandError.self) {
			try handler.execute(context(keys: keys), request(["sr+m", "VO-D"]))
		}
		#expect(keys.pressed.isEmpty)
	}

	@Test("a MALFORMED KEYSTROKE stops the batch too, and says what is wrong with the id")
	func aMalformedKeystrokeStopsTheWholeBatch() throws {
		let keys = FakeKeyPresser()
		do {
			_ = try handler.execute(context(keys: keys), request(["sr+m", "meta+l"]))
			Issue.record("expected 'meta+l' to be refused")
		} catch let error as CommandError {
			#expect(error.description.contains("is not a key name"))
		}
		#expect(keys.pressed.isEmpty)
	}

	@Test("A KEYSTROKE GOES TO THE KEY PRESSER, which is the only place a gesture goes")
	func aKeystrokeTakesTheSystemRoute() throws {
		let keys = FakeKeyPresser()
		let value = try handler.execute(context(keys: keys), request(["command+l"]))
		let result = try #require(value as? GestureResult)

		#expect(keys.describedPresses == ["command+l"])
		#expect(result.pressed.map(\.gesture) == ["command+l"])
	}

	@Test("a batch may mix chords, `sr` chords and bare keys, and they go out in order")
	func aBatchMayMixEveryShapeOfKeystroke() throws {
		let keys = FakeKeyPresser()
		let value = try handler.execute(
			context(keys: keys), request(["command+l", "sr+f3", "enter", "h"]))
		let result = try #require(value as? GestureResult)

		#expect(keys.describedPresses == ["command+l", "control+option+f3", "return", "h"])
		#expect(result.pressed.map(\.gesture) == keys.describedPresses)
	}

	@Test("A REFUSAL IS `invalidGesture`, carrying the id and the reason an agent can branch on")
	func aRefusalCarriesItsCode() throws {
		let keys = FakeKeyPresser()
		do {
			_ = try handler.execute(context(keys: keys), request(["command+l", "kb:enter"]))
			Issue.record("expected 'kb:enter' to be refused")
		} catch let error as CommandError {
			#expect(error.code == .invalidGesture)
			#expect(error.data == ["gesture": "kb:enter", "reason": "sourcePrefix"])
			#expect(error.description.contains("write 'enter'"))
		}
		#expect(keys.pressed.isEmpty)
	}

	@Test("each refusal reason reaches the agent in `data`, under the contract's own spelling")
	func everyReasonTravels() throws {
		let cases: [(String, GestureRefusal)] = [
			("go to desktop", .malformed), ("l+command", .modifierAfterKey), ("a+a", .repeated),
			("windows+d", .notOnPlatform), ("nvda+f7", .otherReader), ("meta+l", .unknownName),
		]
		for (gesture, reason) in cases {
			do {
				_ = try handler.execute(context(), request([gesture]))
				Issue.record("expected '\(gesture)' to be refused")
			} catch let error as CommandError {
				#expect(error.code == .invalidGesture, "\(gesture)")
				#expect(error.data["reason"] == reason.rawValue, "\(gesture)")
				#expect(error.data["gesture"] == gesture)
			}
		}
	}

	@Test("A CHARACTER THE LAYOUT CANNOT PRODUCE IS REFUSED BEFORE THE FIRST PRESS, naming the layout")
	func anUnreachableCharacterPressesNothing() throws {
		let keys = FakeKeyPresser()
		keys.unreachable = ["ç"]
		let permissions = FakePermissionBroker(state: .notGranted)
		do {
			_ = try handler.execute(
				context(keys: keys, permissions: permissions), request(["command+l", "command+ç"]))
			Issue.record("expected 'command+ç' to be refused")
		} catch let error as CommandError {
			#expect(error.code == .invalidGesture)
			#expect(error.data == ["gesture": "command+ç", "reason": "unreachableCharacter"])
			#expect(error.description.contains("'ç'"))
			#expect(error.description.contains(FakeMachineDescriber.invented.keyboardLayout))
		}
		#expect(keys.pressed.isEmpty)
		#expect(permissions.requests.isEmpty)
	}

	@Test("a layout the machine cannot name is still refused, in words that do not invent one")
	func anUnnamedLayoutIsNotInvented() throws {
		let keys = FakeKeyPresser()
		keys.unreachable = ["ç"]
		let machine = FakeMachineDescriber()
		machine.machine.keyboardLayout = ""
		do {
			_ = try handler.execute(context(keys: keys, machine: machine), request(["command+ç"]))
			Issue.record("expected 'command+ç' to be refused")
		} catch let error as CommandError {
			#expect(error.description.contains("the keyboard layout active on this machine"))
		}
	}

	@Test("the transcript records what the bridge UNDERSTOOD, not what it was handed")
	func theTranscriptRecordsTheUnderstanding() throws {
		let transcript = FakeTranscript()
		_ = try handler.execute(context(transcript: transcript), request(["Command+L", "sr+m"]))
		#expect(transcript.gestures == ["command+l", "control+option+m"])
	}

	@Test("a keystroke this machine cannot press is reported with the id that failed")
	func anUnpressableKeystrokeIsNamed() throws {
		let keys = FakeKeyPresser()
		keys.failures["command+ç"] = KeyPressFailure(
			"the keyboard layout active on this machine has no key that produces 'ç'")
		do {
			_ = try handler.execute(context(keys: keys), request(["command+ç"]))
			Issue.record("expected the press to fail")
		} catch let error as CommandError {
			#expect(error.description.contains("'command+ç' could not be pressed"))
			#expect(error.description.contains("no key that produces"))
		}
	}

	@Test("A GESTURE ASKS FOR THE ACCESSIBILITY GRANT, exactly as a `typeText` does")
	func aKeystrokeAsksForTheGrant() throws {
		let permissions = FakePermissionBroker(state: .granted)
		let keys = FakeKeyPresser()
		_ = try handler.execute(
			context(keys: keys, permissions: permissions), request(["command+l"]))
		#expect(permissions.statusReads == [.accessibility])
		#expect(permissions.requests.isEmpty)
		#expect(keys.describedPresses == ["command+l"])
	}

	@Test("AN EMPTY BATCH ASKS THE BROKER NOTHING AT ALL")
	func anEmptyBatchNeverTouchesTheBroker() throws {
		let permissions = FakePermissionBroker(state: .notGranted)
		_ = try handler.execute(context(permissions: permissions), request([]))
		#expect(permissions.requests.isEmpty)
		#expect(permissions.statusReads.isEmpty)
	}

	@Test("WITHOUT THE GRANT, NOTHING IS PRESSED, and no other route is offered")
	func withoutTheGrantNothingMoves() throws {
		let permissions = FakePermissionBroker(state: .notGranted)
		let keys = FakeKeyPresser()
		do {
			_ = try handler.execute(
				context(keys: keys, permissions: permissions), request(["sr+m", "command+l"]))
			Issue.record("expected the missing grant to refuse the batch")
		} catch let error as CommandError {
			#expect(error.description.contains("System Settings"))
			#expect(error.description.contains("nothing was pressed"))
			#expect(!error.description.contains("COMMAND NAMES"))
		}
		#expect(permissions.requests == [.accessibility])
		#expect(keys.pressed.isEmpty)
	}

	@Test("each press owns the span the ring stood at either side of ITS dispatch")
	func eachPressOwnsItsOwnSpan() throws {
		let keys = FakeKeyPresser()
		let ctx = context(keys: keys)
		let buffer = try #require(ctx.speech)
		keys.onPress = { keystroke in
			buffer.append(CapturedUtterance(text: "said after \(keystroke.described)"))
		}
		let value = try handler.execute(ctx, request(["sr+m", "command+l"], graceMs: 50))
		let pressed = try #require(value as? GestureResult).pressed
		#expect(pressed.count == 2)
		#expect(pressed[0].speechFrom == 1)
		#expect(pressed[0].speechTo == 2)
		#expect(pressed[1].speechFrom == 2)
		#expect(pressed[1].speechTo == 3)
	}

	@Test("a gesture that said nothing has an EMPTY span rather than a missing one")
	func aSilentGestureHasAnEmptySpan() throws {
		let value = try handler.execute(context(), request(["sr+m"], graceMs: 0))
		let result = try #require(value as? GestureResult)
		let press = try #require(result.pressed.first)
		#expect(press.speechFrom == press.speechTo)
		#expect(result.speech.isEmpty)
	}

	@Test("the reported window spans the WHOLE batch, and the entries carry their own indices")
	func theWindowSpansTheBatch() throws {
		let keys = FakeKeyPresser()
		let ctx = context(keys: keys)
		let buffer = try #require(ctx.speech)
		keys.onPress = { _ in buffer.append(CapturedUtterance(text: "spoken")) }
		let value = try handler.execute(ctx, request(["sr+m", "command+l"], graceMs: 50))
		let gesture = try #require(value as? GestureResult)
		#expect(gesture.speechFrom == 1)
		#expect(gesture.speechTo == 3)
		#expect(gesture.speech.map(\.index) == [1, 2])
	}

	@Test("`state` is never sampled: this bridge does not list `query.state`")
	func stateIsAlwaysNil() throws {
		let value = try handler.execute(context(), request(["sr+m"]))
		let result = try #require(value as? GestureResult)
		#expect(result.state == nil)
	}

	@Test("a press failure on a machine with no reader says so, and says how to start one")
	func aMissingReaderIsNamedOnAFailure() throws {
		let keys = FakeKeyPresser()
		keys.failures["control+option+m"] = KeyPressFailure("the event could not be posted")
		do {
			_ = try handler.execute(
				context(liveness: FakeReaderLiveness(isRunning: false), keys: keys), request(["sr+m"]))
			Issue.record("expected the press to fail")
		} catch let error as CommandError {
			#expect(error.description.contains("the event could not be posted"))
			#expect(error.description.contains("not running at all"))
			#expect(error.description.contains("Command-F5"))
		}
	}

	@Test("the same failure with the reader present is reported as itself")
	func aPressFailureWithAHealthyReaderIsReportedAsItself() throws {
		let keys = FakeKeyPresser()
		keys.failures["control+option+m"] = KeyPressFailure("the event could not be posted")
		do {
			_ = try handler.execute(
				context(liveness: FakeReaderLiveness(isRunning: true), keys: keys), request(["sr+m"]))
			Issue.record("expected the press to fail")
		} catch let error as CommandError {
			#expect(error.description.contains("the event could not be posted"))
			#expect(!error.description.contains("not running at all"))
		}
	}

	@Test("liveness is NOT asked on a healthy run, because the answer costs a lookup")
	func livenessIsNotAskedWhenNothingFailed() throws {
		let liveness = FakeReaderLiveness()
		_ = try handler.execute(context(liveness: liveness), request(["sr+m", "command+l"]))
		#expect(liveness.asked == 0)
	}

	@Test("liveness is not asked for a REFUSED id either -- that is the agent's mistake")
	func livenessIsNotAskedForARefusedId() throws {
		let liveness = FakeReaderLiveness()
		_ = try? handler.execute(context(liveness: liveness), request(["go to desktop"]))
		#expect(liveness.asked == 0)
	}

	@Test("the announce IS SPOKEN, in BOTH modes -- 13.10 made that keepable")
	func announceIsSpokenInEitherMode() throws {
		for mode in [CaptureMode.silent, .live] {
			let announcer = FakeAnnouncer()
			let keys = FakeKeyPresser()
			_ = try handler.execute(
				context(mode: mode, keys: keys, announcer: announcer),
				request(["sr+d"], announce: "moving to the desktop"))
			#expect(announcer.spoken == ["moving to the desktop"])
			#expect(keys.describedPresses == ["control+option+d"])
		}
	}

	@Test("a warning that could not be spoken PRESSES NOTHING")
	func anUnspeakableWarningStopsEverything() throws {
		let announcer = FakeAnnouncer()
		announcer.fails = true
		let keys = FakeKeyPresser()
		do {
			_ = try handler.execute(
				context(mode: .silent, keys: keys, announcer: announcer),
				request(["sr+d"], announce: "moving to the desktop"))
			Issue.record("expected the gesture to be refused when the human could not be warned")
		} catch let error as CommandError {
			#expect(error.description.contains("could not be warned"))
			#expect(error.description.contains("empty"))
		}
		#expect(keys.pressed.isEmpty)
	}

	@Test("whitespace is not an announcement, so nothing is said and nothing is refused")
	func whitespaceAnnounceIsAbsence() throws {
		let keys = FakeKeyPresser()
		_ = try handler.execute(
			context(mode: .silent, keys: keys), request(["sr+d"], announce: "   "))
		#expect(keys.describedPresses == ["control+option+d"])
	}

	@Test("it declares that it MOVES the user's machine")
	func itMutatesTheReader() {
		#expect(handler.mutatesReader)
		#expect(!handler.availableBeforeHello)
		#expect(handler.resetsInactivity)
	}

	@Test("pressed before `hello`, it says so rather than crashing")
	func withoutAReaderEdgeItSaysSo() throws {
		let bare = SessionContext(
			clock: FakeClock(), transcript: FakeTranscript(), attended: true, close: { _ in })
		#expect(throws: CommandError.self) {
			try handler.execute(bare, request(["sr+m"]))
		}
	}

	@Test("`sr+m` GOES TO THE KEY PRESSER, resolved against what the machine says")
	func srReachesTheKeyPresser() throws {
		let keys = FakeKeyPresser()
		_ = try PressGestureHandler().execute(context(keys: keys), request(["sr+m"]))

		#expect(
			keys.pressed == [
				Keystroke(
					modifiers: [.control, .option], keys: [.character("m")],
					holdsReaderModifier: true)
			])
	}

	@Test("THE BINDING IS READ PER CALL, not once and remembered")
	func theBindingIsReadEveryTime() throws {
		let modifier = FakeReaderModifierSetting()
		let context = context(readerModifier: modifier)
		_ = try PressGestureHandler().execute(context, request(["sr+m", "sr+d"]))
		#expect(modifier.reads == 1)
		_ = try PressGestureHandler().execute(context, request(["sr+m"]))
		#expect(modifier.reads == 2)
	}

	@Test("A REFUSED `sr` PRESSES NOTHING AT ALL, even from the end of a batch")
	func aRefusedSrPressesNothing() {
		let keys = FakeKeyPresser()
		let context = context(keys: keys, readerModifier: FakeReaderModifierSetting(.capsLock))
		#expect(throws: CommandError.self) {
			_ = try PressGestureHandler().execute(context, request(["command+l", "sr+m"]))
		}
		#expect(keys.pressed.isEmpty)
	}

	@Test("the refusal reaches the agent with the reason, not a bare failure")
	func theRefusalCarriesItsReason() {
		let context = context(readerModifier: FakeReaderModifierSetting(.capsLock))
		do {
			_ = try PressGestureHandler().execute(context, request(["sr+m"]))
			Issue.record("expected a refusal")
		} catch let failure as CommandError {
			#expect(failure.description.contains("Caps Lock"))
			#expect(failure.data["reason"] == "readerKeyUnresolved")
		} catch {
			Issue.record("unexpected error: \(error)")
		}
	}

	@Test("what the transcript and the result record is the RESOLVED spelling")
	func theRecordSaysWhatWentOut() throws {
		let transcript = FakeTranscript()
		let context = context(transcript: transcript)
		let result = try PressGestureHandler().execute(context, request(["sr+m"]))

		#expect(transcript.gestures == ["control+option+m"])
		let pressed = try #require(result as? GestureResult).pressed
		#expect(pressed.map(\.gesture) == ["control+option+m"])
	}

	@Test("an `sr` chord costs the Accessibility grant, like any other keystroke")
	func srCostsTheGrant() throws {
		let permissions = FakePermissionBroker(state: .notGranted)
		let context = context(permissions: permissions)
		#expect(throws: CommandError.self) {
			_ = try PressGestureHandler().execute(context, request(["sr+m"]))
		}
		#expect(permissions.requests == [Permission.accessibility])
	}
}
