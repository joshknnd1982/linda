# A part of NonVisual Desktop Access (NVDA)
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Reading from the screen what is in a window that says nothing of itself through AT-SPI.

NVDAObjects.X11.X11Window gives such a window the focus and says its title, and nothing in it can be
asked for. On Windows NVDA can read what many such programs draw through its display model. X has nothing
like it, so the text is recognized with Tesseract here:

- all of the window, once, as it first gets the focus;
- after a key that may move in the window, as Tab, an arrow or Enter may, the part of it that the key
  changed. That is where a program shows what is chosen: a button's focus ring, a menu's highlighted line.

What a key changed is the difference between the window as it stood before the key and as it stands once it
has come to rest. A move takes the highlight from one place and puts it on another, and both have
changed, so the place read last is left out. A change with no text in it is said as unknown, as an object
with no role is. A window that does not come to rest after a key, as a film or a game with moving pictures,
is not read then: what the key did cannot be told from what moves by itself.

The screen is read and recognized on a thread for each look. A newer look, or the focus leaving the window,
ends the older one. Nothing about the keys is kept or logged.
"""

import queue
import threading
import time
from collections import Counter, deque
from collections.abc import Iterable
from dataclasses import dataclass, field

import config
from locationHelper import RectLTRB
from logHandler import log

from . import tesseract, x11Windows

#: The pixels, across and down, of the cells two pictures of a window are compared by. They are low, as the
#: lines of a menu touch, and the edge of one must not take much of the next.
CELL_WIDTH, CELL_HEIGHT = 8, 4
#: How many cells apart two changes may be, across and down, to be one: a word's gaps are wider than those
#: between the lines of a menu.
REACH_ACROSS, REACH_DOWN = 2, 2
#: The most cells, across and down, of a change that is no more than a blinking text cursor.
CURSOR_ACROSS, CURSOR_DOWN = 2, 8
#: Seconds between two pictures of a window that is waited for to come to rest.
REST_INTERVAL = 0.25
#: Seconds a window is waited for to come to rest after a key.
REST_AFTER_KEY = 2.0
#: Seconds a window is waited for to come to rest, and to have text, as it opens: a program may map its
#: window some time before it draws in it.
REST_AS_OPENED = 4.0
#: The share of the window that a change is at least, for all of the window to be read again.
WHOLE_SHARE = 0.5
#: The pixels of plain background put round what is recognized: Tesseract reads text at an image's edge
#: badly, and what is really round a change is cut text, which it reads as signs.
MARGIN = 12
#: How sure of a word, in percent, Tesseract is at least, for the word to be said: it takes the frames of
#: buttons and fields for letters, and is not sure of them.
LEAST_CONFIDENCE = 50
#: How many windows are remembered as read, so that coming back to one says its title alone.
REMEMBERED_WINDOWS = 100

_Cell = tuple[int, int]


@dataclass(frozen=True)
class _Picture:
	"""A window's part of the screen, popup menus of its program included: where it is, and its pixels,
	four bytes each in the order blue, green, red and one unused."""

	area: RectLTRB
	popups: tuple[RectLTRB, ...]
	pixels: bytes


@dataclass
class _Look:
	"""One look at a window; ended by setting cancelled."""

	windowId: int
	#: Whether all of the window is to be read, as when it opens.
	isFirst: bool
	#: Whether a key that asks for the next control was pressed, after which something is always said.
	isTab: bool = False
	cancelled: threading.Event = field(default_factory=threading.Event)


_lock = threading.Lock()
_look: _Look | None = None
#: The window with the focus, as it stood when it was last looked at.
_before: _Picture | None = None
#: The parts of that window read last, in the screen's coordinates.
_lastRead: list[RectLTRB] = []
_readWindows: deque[int] = deque(maxlen=REMEMBERED_WINDOWS)
_isRegistered = False
_hasSaidWhyNot = False


def isEnabled() -> bool:
	return config.conf["tesseractOcr"]["readSilentWindows"]


def gainedFocus(windowId: int) -> None:
	"""The window, which offers nothing through AT-SPI, has the focus, and its title is being said."""
	global _isRegistered, _before, _lastRead
	if not _isRegistered:
		import inputCore

		inputCore.decide_executeGesture.register(_onGesture)
		_isRegistered = True
	_cancel()
	with _lock:
		_before, _lastRead = None, []
	if isEnabled():
		_start(_Look(windowId, isFirst=windowId not in _readWindows))


def lostFocus() -> None:
	_cancel()


def _onGesture(gesture) -> bool:
	"""Look at the window again after a key that may move in it. Never holds the key back."""
	from keyboardHandler import KeyboardInputGesture

	if not isinstance(gesture, KeyboardInputGesture) or gesture.isModifier or not isEnabled():
		return True
	import api
	import winUser
	from NVDAObjects.X11 import X11Window

	focus = api.getFocusObject()
	if not isinstance(focus, X11Window) or "NVDA" in gesture.modifierNames:
		return True
	if gesture.isCharacter and gesture.vkCode != winUser.VK_SPACE:
		# What is typed is said as it is typed.
		return True
	_cancel()
	_start(
		_Look(
			focus.windowId,
			isFirst=focus.windowId not in _readWindows,
			isTab=gesture.vkCode == winUser.VK_TAB,
		)
	)
	return True


def _cancel() -> None:
	global _look
	with _lock:
		look, _look = _look, None
	if look is not None:
		look.cancelled.set()


def _start(look: _Look) -> None:
	global _look
	with _lock:
		_look = look
	threading.Thread(target=_run, args=(look,), name="silentWindow", daemon=True).start()


def _run(look: _Look) -> None:
	try:
		text = _read(look)
	except Exception:  # noqa: BLE001
		log.debugWarning("Silent window: it could not be read from the screen", exc_info=True)
		# Translators: Reported when recognition (e.g. OCR) fails.
		text = _("Recognition failed")
	if text:
		import queueHandler

		queueHandler.queueFunction(queueHandler.eventQueue, _say, look, text)


def _say(look: _Look, text: str) -> None:
	"""On the main thread: say what a look found, unless it has been ended meanwhile."""
	import ui

	if not look.cancelled.is_set():
		ui.message(text)


def _read(look: _Look) -> str | None:
	"""What is to be said of the window, or None for nothing."""
	from . import sessionLock

	if sessionLock.isLocked():
		return None
	if look.isFirst:
		return _readOpened(look)
	with _lock:
		before = _before
	picture, isAtRest = _pictureAtRest(look, REST_AFTER_KEY)
	if picture is None or look.cancelled.is_set():
		return None
	nothingToTell = _("unknown") if look.isTab else None
	if not isAtRest or before is None or (before.area != picture.area and before.popups == picture.popups):
		# It moves by itself, or there is nothing to compare it with, as when a window read before has the
		# focus again or has another size.
		_remember(look, picture, [])
		return nothingToTell
	with _lock:
		lastRead = list(_lastRead)
	parts = _changedParts(before, picture, lastRead)
	if not parts:
		_remember(look, picture, lastRead)
		return nothingToTell
	if tesseract.getUnavailableReason():
		_remember(look, picture, parts)
		return _("unknown")
	if sum(_size(part) for part in parts) >= WHOLE_SHARE * _size(picture.area):
		parts = [picture.area]
	text = _recognize(look, picture, parts)
	if text is None:
		return None
	_remember(look, picture, [] if parts == [picture.area] else parts)
	return text or _("unknown")


def _readOpened(look: _Look) -> str | None:
	"""All the text of a window that has just opened, or why there is none."""
	global _hasSaidWhyNot
	if reason := tesseract.getUnavailableReason():
		picture = _takePicture(look.windowId)
		if picture is not None and not look.cancelled.is_set():
			_remember(look, picture, [])
			_readWindows.append(look.windowId)
		if _hasSaidWhyNot:
			return None
		_hasSaidWhyNot = True
		# Translators: Said of a window whose program gives no information to screen readers, when its text
		# cannot be recognized either. {reason} says why, such as that Tesseract is not installed.
		return _("This window cannot be read. {reason}").format(reason=reason)
	deadline = time.monotonic() + REST_AS_OPENED
	recognized: bytes | None = None
	while True:
		picture, _isAtRest = _pictureAtRest(look, max(REST_INTERVAL, deadline - time.monotonic()))
		if picture is None or look.cancelled.is_set():
			return None
		text = ""
		if picture.pixels != recognized:
			recognized = picture.pixels
			found = _recognize(look, picture, [picture.area])
			if found is None:
				return None
			text = found
		if text or time.monotonic() >= deadline:
			_remember(look, picture, [])
			_readWindows.append(look.windowId)
			# Translators: Said of a window whose program gives no information to screen readers, when no
			# text was recognized in it.
			return text or _("No text found in this window")


def _remember(look: _Look, picture: _Picture, parts: list[RectLTRB]) -> None:
	global _before, _lastRead
	with _lock:
		if _look is look:
			_before, _lastRead = picture, parts


def _pictureAtRest(look: _Look, limit: float) -> tuple[_Picture | None, bool]:
	"""A picture of the window once two in a row are alike, and whether that came about within limit
	seconds; no picture when the window has gone or the look was ended."""
	deadline = time.monotonic() + limit
	previous: _Picture | None = None
	while True:
		if look.cancelled.wait(REST_INTERVAL):
			return None, False
		picture = _takePicture(look.windowId)
		if picture is None:
			return None, False
		if (
			previous is not None
			and previous.area == picture.area
			and previous.popups == picture.popups
			and not _groups(_changedCells(previous, picture))
		):
			return picture, True
		if time.monotonic() >= deadline:
			return picture, False
		previous = picture


def _takePicture(windowId: int) -> _Picture | None:
	from .screenBitmap import ScreenBitmap

	location = x11Windows.location(windowId)
	if location is None:
		return None
	left, top, width, height = location
	if width <= 0 or height <= 0:
		return None
	window = RectLTRB(left, top, left + width, top + height)
	popups = tuple(RectLTRB(x, y, x + w, y + h) for x, y, w, h in x11Windows.popups(windowId))
	area = RectLTRB.fromCollection(window, *popups) if popups else window
	width, height = area.right - area.left, area.bottom - area.top
	pixels = ScreenBitmap(width, height).capturePixels(area.left, area.top, width, height)
	return _Picture(area, popups, bytes(pixels))


def _size(rect: RectLTRB) -> int:
	return (rect.right - rect.left) * (rect.bottom - rect.top)


def _changedCells(before: _Picture, after: _Picture) -> set[_Cell]:
	"""The cells, by column and row, that differ between two pictures of the same area."""
	stride = (after.area.right - after.area.left) * 4
	step = CELL_WIDTH * 4
	old, new = memoryview(before.pixels), memoryview(after.pixels)
	cells: set[_Cell] = set()
	for y, start in enumerate(range(0, len(new), stride)):
		oldLine, newLine = old[start : start + stride], new[start : start + stride]
		if oldLine == newLine:
			continue
		row = y // CELL_HEIGHT
		for column, x in enumerate(range(0, stride, step)):
			if (column, row) not in cells and oldLine[x : x + step] != newLine[x : x + step]:
				cells.add((column, row))
	return cells


def _groups(cells: Iterable[_Cell]) -> list[tuple[int, int, int, int]]:
	"""The changes that cells make up, each as its first column and row and the ones after its last, top
	first. A change as small as a text cursor is none."""
	left = set(cells)
	groups = []
	while left:
		waiting = [left.pop()]
		members = []
		while waiting:
			column, row = waiting.pop()
			members.append((column, row))
			for near in [
				(column + across, row + down)
				for across in range(-REACH_ACROSS, REACH_ACROSS + 1)
				for down in range(-REACH_DOWN, REACH_DOWN + 1)
			]:
				if near in left:
					left.remove(near)
					waiting.append(near)
		columns = [column for column, _row in members]
		rows = [row for _column, row in members]
		group = min(columns), min(rows), max(columns) + 1, max(rows) + 1
		if group[2] - group[0] > CURSOR_ACROSS or group[3] - group[1] > CURSOR_DOWN:
			groups.append(group)
	return sorted(groups, key=lambda group: (group[1], group[0]))


def _changedParts(before: _Picture, after: _Picture, lastRead: list[RectLTRB]) -> list[RectLTRB]:
	"""The parts of the screen to read after a key: a menu that opened, or else what changed, without the
	place read last, which a move changes as well by leaving it."""
	opened = [popup for popup in after.popups if popup not in before.popups]
	if opened or before.area != after.area:
		return opened
	area = after.area
	cells = _changedCells(before, after)
	groups = _groups(cell for cell in cells if not _isWithin(cell, area, lastRead)) or _groups(cells)
	# The edge of a place left may be a strip of a cell's height: it is a change of its own only alone.
	groups = [group for group in groups if group[3] - group[1] > 1] or groups
	return [
		RectLTRB(
			area.left + left * CELL_WIDTH,
			area.top + top * CELL_HEIGHT,
			min(area.left + right * CELL_WIDTH, area.right),
			min(area.top + bottom * CELL_HEIGHT, area.bottom),
		)
		for left, top, right, bottom in groups
	]


def _isWithin(cell: _Cell, area: RectLTRB, parts: list[RectLTRB]) -> bool:
	x, y = area.left + cell[0] * CELL_WIDTH, area.top + cell[1] * CELL_HEIGHT
	return any(part.left <= x < part.right and part.top <= y < part.bottom for part in parts)


def _recognize(look: _Look, picture: _Picture, parts: list[RectLTRB]) -> str | None:
	"""The text in parts of a picture, a line of the screen to a line; None when the look was ended."""
	from contentRecog import RecogImageInfo
	from contentRecog.tesseractOcr import TesseractOcr

	from . import screenBitmap

	area = picture.area
	around = RectLTRB.fromCollection(*parts)
	width, height = around.right - around.left, around.bottom - around.top
	stride = (area.right - area.left) * 4
	first = (around.left - area.left) * 4
	rows = [
		picture.pixels[y * stride + first : y * stride + first + width * 4]
		for y in range(around.top - area.top, around.bottom - area.top)
	]
	background = Counter(row[x : x + 4] for row in rows for x in range(0, width * 4, 4 * CELL_WIDTH))
	plain = background.most_common(1)[0][0]
	side, width, height = plain * MARGIN, width + 2 * MARGIN, height + 2 * MARGIN
	pixels = bytearray(plain * width * MARGIN)
	for row in rows:
		pixels += side + row + side
	pixels += plain * width * MARGIN
	recognizer = TesseractOcr(isSparse=True, leastConfidence=LEAST_CONFIDENCE)
	info = RecogImageInfo.createFromRecognizer(
		around.left - MARGIN, around.top - MARGIN, width, height, recognizer
	)
	results: queue.SimpleQueue = queue.SimpleQueue()
	recognizer.recognize(
		screenBitmap.toPixelArray(pixels, width, height, info.recogWidth, info.recogHeight),
		info,
		results.put,
	)
	while True:
		if look.cancelled.is_set():
			recognizer.cancel()
			return None
		try:
			result = results.get(timeout=0.1)
			break
		except queue.Empty:
			continue
	if isinstance(result, Exception):
		raise result
	lines = []
	for words in result.data:
		line = " ".join(word["text"] for word in words if _isIn(word, info, parts))
		# Pictures and borders are recognized as signs.
		if any(character.isalnum() for character in line):
			lines.append(line)
	return "\n".join(lines)


def _isIn(word: dict, info, parts: list[RectLTRB]) -> bool:
	"""Whether the middle of a recognized word is in one of the parts."""
	x = info.convertXToScreen(word["x"] + word["width"] / 2)
	y = info.convertYToScreen(word["y"] + word["height"] / 2)
	return any(part.left <= x < part.right and part.top <= y < part.bottom for part in parts)
