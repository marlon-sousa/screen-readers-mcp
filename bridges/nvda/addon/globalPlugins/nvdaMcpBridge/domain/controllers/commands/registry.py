# nvdaMcpBridge domain -- the command registry: the explicit command -> handler map.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: the composition point for command handlers, a hand-written map of every wire command to its handler.
# BUILT BY: wiring.py in production; the test builder in unit tests.
# USED BY: the Session, which looks a command up and calls execute.
# Handlers are stateless singletons shared by every session; per-session state lives in the SessionContext.

from __future__ import annotations

from typing import TYPE_CHECKING

from .... import protocol
from .announce import AnnounceHandler
from .ask_user import AskUserHandler
from .bye import ByeHandler
from .command_handler import CommandHandler
from .echo import EchoHandler
from .get_braille import GetBrailleHandler
from .get_config import GetConfigHandler
from .get_document_snapshot import GetDocumentSnapshotHandler
from .get_focus_info import GetFocusInfoHandler
from .get_guidance import GetGuidanceHandler
from .get_last_speech import GetLastSpeechHandler
from .get_log import GetLogHandler
from .get_log_position import GetLogPositionHandler
from .get_next_speech_index import GetNextSpeechIndexHandler
from .get_speech import GetSpeechHandler
from .get_state import GetStateHandler
from .hello import HelloHandler
from .listen_to_user import ListenToUserHandler
from .ping import PingHandler
from .press_gesture import PressGestureHandler
from .set_config import SetConfigHandler
from .set_log_level import SetLogLevelHandler
from .set_state import SetStateHandler
from .type_text import TypeTextHandler
from .wait_for_log import WaitForLogHandler
from .wait_for_speech import WaitForSpeechHandler
from .wait_for_speech_to_finish import WaitForSpeechToFinishHandler
from .wait_for_user_reply import WaitForUserReplyHandler

if TYPE_CHECKING:
	from ...ports.adapter_factory import AdapterFactory
	from ...ports.machine_describer import MachineDescriber

NVDA_FEATURES: tuple[protocol.Feature, ...] = (
	protocol.Feature.INPUT_KEYS,
	protocol.Feature.INPUT_TEXT,
	protocol.Feature.INTERACT_ANNOUNCE,
	protocol.Feature.INTERACT_ASK,
	protocol.Feature.INTERACT_LISTEN,
	protocol.Feature.QUERY_SPEECH,
	protocol.Feature.QUERY_BRAILLE,
	protocol.Feature.QUERY_FOCUS,
	protocol.Feature.QUERY_STATE,
	protocol.Feature.QUERY_CONFIG,
	protocol.Feature.QUERY_LOG,
	protocol.Feature.QUERY_PAGE,
	protocol.Feature.QUERY_GUIDANCE,
	protocol.Feature.CONTROL_SCREEN_READER_STATE,
	protocol.Feature.CONTROL_SCREEN_READER_CONFIG,
	protocol.Feature.CONTROL_SCREEN_READER_LOG_LEVEL,
)


def build_command_registry(
	factory: AdapterFactory,
	machine: MachineDescriber,
	nvda_version: str,
	bridge_version: str = "unknown",
) -> dict[str, CommandHandler]:
	reader = protocol.ReaderInfo(name="nvda", version=nvda_version)
	features = list(NVDA_FEATURES)
	registry: dict[str, CommandHandler] = {
		protocol.Command.HELLO: HelloHandler(factory, reader, features, machine, bridge_version),
		protocol.Command.BYE: ByeHandler(),
		protocol.Command.PING: PingHandler(),
		protocol.Command.ECHO: EchoHandler(),
		protocol.Command.PRESS_GESTURE: PressGestureHandler(),
		protocol.Command.TYPE_TEXT: TypeTextHandler(),
		protocol.Command.GET_SPEECH: GetSpeechHandler(),
		protocol.Command.GET_LAST_SPEECH: GetLastSpeechHandler(),
		protocol.Command.GET_NEXT_SPEECH_INDEX: GetNextSpeechIndexHandler(),
		protocol.Command.WAIT_FOR_SPEECH: WaitForSpeechHandler(),
		protocol.Command.WAIT_FOR_SPEECH_TO_FINISH: WaitForSpeechToFinishHandler(),
		protocol.Command.GET_BRAILLE: GetBrailleHandler(),
		protocol.Command.ANNOUNCE: AnnounceHandler(),
		protocol.Command.ASK_USER: AskUserHandler(),
		protocol.Command.WAIT_FOR_USER_REPLY: WaitForUserReplyHandler(),
		protocol.Command.GET_FOCUS_INFO: GetFocusInfoHandler(),
		protocol.Command.GET_STATE: GetStateHandler(),
		protocol.Command.SET_STATE: SetStateHandler(),
		protocol.Command.GET_CONFIG: GetConfigHandler(),
		protocol.Command.SET_CONFIG: SetConfigHandler(),
		protocol.Command.GET_LOG: GetLogHandler(),
		protocol.Command.GET_LOG_POSITION: GetLogPositionHandler(),
		protocol.Command.WAIT_FOR_LOG: WaitForLogHandler(),
		protocol.Command.SET_LOG_LEVEL: SetLogLevelHandler(),
		protocol.Command.GET_GUIDANCE: GetGuidanceHandler(),
		protocol.Command.GET_DOCUMENT_SNAPSHOT: GetDocumentSnapshotHandler(),
		protocol.Command.LISTEN_TO_USER: ListenToUserHandler(),
	}
	return registry
