import ctypes
import json
import os
import struct
import sys
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


APP_TITLE = "MID to Keymap"
DEFAULT_MAP_FILE = "heartopia_chromatic_keymap.json"
CONFIG_FILE = Path(__file__).with_name("config.json")
CONFIG_VERSION = 1
MAX_OVERLAPPED_SAME_NOTE = 3
HOTKEY_PLAY_VK = 0x77  # F8
HOTKEY_PAUSE_VK = 0x78  # F9
HOTKEY_STOP_VK = 0x79  # F10
HOTKEY_RESTART_VK = 0x7A  # F11
HOTKEY_EMERGENCY_STOP_VK = 0x7B  # F12

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

VK_CODES = {
    **{chr(code): code for code in range(ord("A"), ord("Z") + 1)},
    **{chr(code).lower(): code for code in range(ord("A"), ord("Z") + 1)},
    **{str(number): 0x30 + number for number in range(10)},
    "space": 0x20,
    "enter": 0x0D,
    "tab": 0x09,
    "esc": 0x1B,
    "escape": 0x1B,
    "backspace": 0x08,
    "shift": 0x10,
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    ";": 0xBA,
    "semicolon": 0xBA,
    "=": 0xBB,
    "equals": 0xBB,
    ",": 0xBC,
    "comma": 0xBC,
    "-": 0xBD,
    "minus": 0xBD,
    ".": 0xBE,
    "period": 0xBE,
    "/": 0xBF,
    "slash": 0xBF,
    "`": 0xC0,
    "grave": 0xC0,
    "[": 0xDB,
    "lbracket": 0xDB,
    "\\": 0xDC,
    "backslash": 0xDC,
    "]": 0xDD,
    "rbracket": 0xDD,
    "'": 0xDE,
    "apostrophe": 0xDE,
}

SCAN_CODES = {
    "esc": 0x01,
    "escape": 0x01,
    "1": 0x02,
    "2": 0x03,
    "3": 0x04,
    "4": 0x05,
    "5": 0x06,
    "6": 0x07,
    "7": 0x08,
    "8": 0x09,
    "9": 0x0A,
    "0": 0x0B,
    "backspace": 0x0E,
    "tab": 0x0F,
    "q": 0x10,
    "w": 0x11,
    "e": 0x12,
    "r": 0x13,
    "t": 0x14,
    "y": 0x15,
    "u": 0x16,
    "i": 0x17,
    "o": 0x18,
    "p": 0x19,
    "[": 0x1A,
    "lbracket": 0x1A,
    "]": 0x1B,
    "rbracket": 0x1B,
    "enter": 0x1C,
    "ctrl": 0x1D,
    "control": 0x1D,
    "a": 0x1E,
    "s": 0x1F,
    "d": 0x20,
    "f": 0x21,
    "g": 0x22,
    "h": 0x23,
    "j": 0x24,
    "k": 0x25,
    "l": 0x26,
    ";": 0x27,
    "semicolon": 0x27,
    "'": 0x28,
    "apostrophe": 0x28,
    "`": 0x29,
    "grave": 0x29,
    "shift": 0x2A,
    "\\": 0x2B,
    "backslash": 0x2B,
    "z": 0x2C,
    "x": 0x2D,
    "c": 0x2E,
    "v": 0x2F,
    "b": 0x30,
    "n": 0x31,
    "m": 0x32,
    ",": 0x33,
    "comma": 0x33,
    ".": 0x34,
    "period": 0x34,
    "/": 0x35,
    "slash": 0x35,
    "alt": 0x38,
    "space": 0x39,
    "-": 0x0C,
    "minus": 0x0C,
    "=": 0x0D,
    "equals": 0x0D,
    "f1": 0x3B,
    "f2": 0x3C,
    "f3": 0x3D,
    "f4": 0x3E,
    "f5": 0x3F,
    "f6": 0x40,
    "f7": 0x41,
    "f8": 0x42,
    "f9": 0x43,
    "f10": 0x44,
    "f11": 0x57,
    "f12": 0x58,
}

for index in range(1, 13):
    VK_CODES[f"f{index}"] = 0x6F + index

MODIFIER_ALIASES = {
    "shift": "shift",
    "ctrl": "ctrl",
    "control": "ctrl",
    "alt": "alt",
}

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

SendInput = user32.SendInput
GetAsyncKeyState = user32.GetAsyncKeyState
ShellExecuteW = shell32.ShellExecuteW
IsUserAnAdmin = shell32.IsUserAnAdmin

ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class MOUSEINPUT(ctypes.Structure):
    _fields_ = (
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    )


class KEYBDINPUT(ctypes.Structure):
    _fields_ = (
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    )


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = (
        ("uMsg", ctypes.c_ulong),
        ("wParamL", ctypes.c_ushort),
        ("wParamH", ctypes.c_ushort),
    )


class INPUT_UNION(ctypes.Union):
    _fields_ = (
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    )


class INPUT(ctypes.Structure):
    _fields_ = (("type", ctypes.c_ulong), ("union", INPUT_UNION))


INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

SendInput.argtypes = (ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int)
SendInput.restype = ctypes.c_uint
GetAsyncKeyState.argtypes = (ctypes.c_int,)
GetAsyncKeyState.restype = ctypes.c_short


@dataclass
class MidiNote:
    midi: int
    start: float
    end: float
    velocity: int
    channel: int
    track: int


@dataclass(frozen=True)
class KeyCombo:
    modifiers: tuple[str, ...]
    keys: tuple[str, ...]
    label: str


class MidiReader:
    def __init__(self, data: bytes):
        self.data = data
        self.offset = 0

    def read(self, size: int) -> bytes:
        chunk = self.data[self.offset : self.offset + size]
        if len(chunk) != size:
            raise ValueError("Arquivo MIDI incompleto.")
        self.offset += size
        return chunk

    def read_u8(self) -> int:
        return self.read(1)[0]

    def read_u16(self) -> int:
        return struct.unpack(">H", self.read(2))[0]

    def read_u32(self) -> int:
        return struct.unpack(">I", self.read(4))[0]

    def read_var_len(self) -> int:
        value = 0
        while True:
            byte = self.read_u8()
            value = (value << 7) | (byte & 0x7F)
            if byte & 0x80 == 0:
                return value

    def skip(self, size: int) -> None:
        self.offset = min(len(self.data), self.offset + max(0, size))


def note_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def parse_note_name(value: str) -> int:
    value = value.strip().upper()
    for name in sorted(NOTE_NAMES, key=len, reverse=True):
        if value.startswith(name):
            octave_text = value[len(name) :]
            return NOTE_NAMES.index(name) + (int(octave_text) + 1) * 12
    raise ValueError(f"Nota invalida: {value}")


def parse_midi_file(path: Path) -> list[MidiNote]:
    reader = MidiReader(path.read_bytes())
    if reader.read(4) != b"MThd":
        raise ValueError("Este arquivo nao parece ser um MIDI valido.")

    header_length = reader.read_u32()
    _format = reader.read_u16()
    track_count = reader.read_u16()
    division = reader.read_u16()
    reader.skip(header_length - 6)

    if division & 0x8000:
        raise ValueError("Divisao SMPTE ainda nao e suportada.")

    ticks_per_beat = division
    tempo_events = [(0, 500000)]
    note_events = []

    for track_index in range(track_count):
        chunk_id = reader.read(4)
        track_length = reader.read_u32()
        track_end = reader.offset + track_length

        if chunk_id != b"MTrk":
            reader.skip(track_length)
            continue

        tick = 0
        running_status = None

        while reader.offset < track_end:
            tick += reader.read_var_len()
            status = reader.read_u8()

            if status < 0x80:
                if running_status is None:
                    raise ValueError("Evento MIDI sem status valido.")
                reader.offset -= 1
                status = running_status
            elif status < 0xF0:
                running_status = status

            if status == 0xFF:
                meta_type = reader.read_u8()
                length = reader.read_var_len()
                start = reader.offset
                if meta_type == 0x51 and length == 3:
                    tempo = int.from_bytes(reader.read(3), "big")
                    tempo_events.append((tick, tempo))
                reader.offset = start + length
                continue

            if status in (0xF0, 0xF7):
                reader.skip(reader.read_var_len())
                continue

            if status >= 0xF0:
                reader.skip(system_message_length(status))
                continue

            event_type = status >> 4
            channel = status & 0x0F
            first = reader.read_u8()
            second = reader.read_u8() if event_type not in (0xC, 0xD) else 0

            if event_type == 0x9 and second > 0:
                note_events.append(("on", tick, first, second, channel, track_index))
            elif event_type == 0x8 or (event_type == 0x9 and second == 0):
                note_events.append(("off", tick, first, second, channel, track_index))

        reader.offset = track_end

    tempo_map = build_tempo_map(tempo_events, ticks_per_beat)
    return pair_notes(note_events, tempo_map, ticks_per_beat)


def system_message_length(status: int) -> int:
    if status in (0xF1, 0xF3):
        return 1
    if status == 0xF2:
        return 2
    return 0


def build_tempo_map(events: list[tuple[int, int]], ticks_per_beat: int) -> list[tuple[int, float, int]]:
    by_tick = {}
    for tick, tempo in events:
        by_tick[tick] = tempo

    seconds = 0.0
    last_tick = 0
    last_tempo = by_tick.get(0, 500000)
    tempo_map = []

    for tick in sorted(by_tick):
        seconds += ((tick - last_tick) * last_tempo) / ticks_per_beat / 1_000_000
        tempo_map.append((tick, seconds, by_tick[tick]))
        last_tick = tick
        last_tempo = by_tick[tick]

    return tempo_map


def ticks_to_seconds(tick: int, tempo_map: list[tuple[int, float, int]], ticks_per_beat: int) -> float:
    selected = tempo_map[0]
    for entry in tempo_map:
        if entry[0] > tick:
            break
        selected = entry
    tempo_tick, tempo_seconds, tempo = selected
    return tempo_seconds + ((tick - tempo_tick) * tempo) / ticks_per_beat / 1_000_000


def pair_notes(
    events: list[tuple[str, int, int, int, int, int]],
    tempo_map: list[tuple[int, float, int]],
    ticks_per_beat: int,
) -> list[MidiNote]:
    active = {}
    notes = []

    def sort_key(event):
        return (event[1], 0 if event[0] == "off" else 1)

    for event_type, tick, midi, velocity, channel, track in sorted(events, key=sort_key):
        key = (track, channel, midi)
        if event_type == "on":
            stack = active.setdefault(key, [])
            if len(stack) >= MAX_OVERLAPPED_SAME_NOTE:
                start_tick, start_velocity = stack.pop(0)
                maybe_append_note(notes, midi, start_tick, tick, start_velocity, channel, track, tempo_map, ticks_per_beat)
            stack.append((tick, velocity))
            continue

        stack = active.get(key)
        if not stack:
            continue

        start_tick, start_velocity = stack.pop(0)
        maybe_append_note(notes, midi, start_tick, tick, start_velocity, channel, track, tempo_map, ticks_per_beat)

    return sorted(notes, key=lambda note: (note.start, note.midi))


def maybe_append_note(
    notes: list[MidiNote],
    midi: int,
    start_tick: int,
    end_tick: int,
    velocity: int,
    channel: int,
    track: int,
    tempo_map: list[tuple[int, float, int]],
    ticks_per_beat: int,
) -> None:
    start = ticks_to_seconds(start_tick, tempo_map, ticks_per_beat)
    end = ticks_to_seconds(end_tick, tempo_map, ticks_per_beat)
    if end > start:
        notes.append(MidiNote(midi, start, end, velocity, channel, track))


def default_nte_map() -> dict[str, str]:
    rows = {
        48: ("z", "x", "c", "v", "b", "n", "m"),
        60: ("a", "s", "d", "f", "g", "h", "j"),
        72: ("q", "w", "e", "r", "t", "y", "u"),
    }
    major_offsets = (0, 2, 4, 5, 7, 9, 11)
    mapping = {}

    for octave_start, keys in rows.items():
        for offset, key in zip(major_offsets, keys):
            mapping[str(octave_start + offset)] = key

        shift_sharps = {
            1: keys[0],
            6: keys[3],
            8: keys[4],
        }
        ctrl_sharps = {
            3: keys[2],
            10: keys[6],
        }

        for offset, key in shift_sharps.items():
            mapping[str(octave_start + offset)] = f"shift+{key}"
        for offset, key in ctrl_sharps.items():
            mapping[str(octave_start + offset)] = f"ctrl+{key}"

    return mapping


def default_heartopia_map() -> dict[str, str]:
    rows = {
        48: (".", "/", ",", "o", "p", "[", "]"),
        60: ("z", "x", "c", "v", "b", "n", "m"),
        72: ("q", "w", "e", "r", "t", "y", "u"),
    }
    black_keys = {
        48: {1: "l", 3: ";", 6: "0", 8: "-", 10: "="},
        60: {1: "s", 3: "d", 6: "g", 8: "h", 10: "j"},
        72: {1: "2", 3: "3", 6: "5", 8: "6", 10: "7"},
    }
    major_offsets = (0, 2, 4, 5, 7, 9, 11)
    mapping = {}

    for octave_start, keys in rows.items():
        for offset, key in zip(major_offsets, keys):
            mapping[str(octave_start + offset)] = key

        for offset, key in black_keys[octave_start].items():
            mapping[str(octave_start + offset)] = key

    mapping["84"] = "i"
    return mapping


def built_in_presets() -> dict[str, dict[str, str]]:
    return {
        "NTE": default_nte_map(),
        "Heartopia": default_heartopia_map(),
    }


def normalize_keymap(data) -> dict[str, str]:
    normalized = {}
    if not isinstance(data, dict):
        return normalized

    for midi, combo in data.items():
        combo_text = str(combo).strip().lower()
        if combo_text:
            normalized[str(int(midi))] = combo_text
    return normalized


def default_config() -> dict:
    presets = built_in_presets()
    return {
        "version": CONFIG_VERSION,
        "active_preset": "NTE",
        "presets": {name: dict(keymap) for name, keymap in presets.items()},
        "playback": {
            "speed": 1.0,
            "transpose": 0,
            "focus_delay_seconds": 3.0,
            "tap_ms": 55,
            "modifier_lead_ms": 45,
            "use_scancode": True,
            "smart_octave": True,
        },
        "keymap": dict(presets["NTE"]),
    }


def normalize_config(data: dict | None) -> dict:
    config = default_config()
    if not isinstance(data, dict):
        return config

    playback = data.get("playback")
    if isinstance(playback, dict):
        config["playback"].update(
            {
                key: playback[key]
                for key in config["playback"]
                if key in playback
            }
        )

    current_keymap = normalize_keymap(data.get("keymap"))

    presets = built_in_presets()
    saved_presets = data.get("presets")
    if isinstance(saved_presets, dict):
        for name, keymap in saved_presets.items():
            preset_name = str(name).strip()
            normalized_keymap = normalize_keymap(keymap)
            if preset_name and normalized_keymap:
                presets[preset_name] = normalized_keymap
    elif current_keymap:
        presets["NTE"] = dict(current_keymap)

    active_preset = str(data.get("active_preset", "NTE")).strip() or "NTE"
    if active_preset not in presets:
        active_preset = "NTE" if "NTE" in presets else next(iter(presets))

    config["active_preset"] = active_preset
    config["presets"] = {name: dict(keymap) for name, keymap in presets.items()}
    config["keymap"] = current_keymap or dict(presets[active_preset])

    return config


def load_config_file() -> dict:
    if not CONFIG_FILE.exists():
        config = default_config()
        save_config_file(config)
        return config

    try:
        return normalize_config(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    except Exception:
        return default_config()


def save_config_file(config: dict) -> None:
    CONFIG_FILE.write_text(
        json.dumps(config, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def parse_combo(raw_combo: str, use_scancode: bool | None = None) -> KeyCombo | None:
    parts = [part.strip().lower() for part in raw_combo.replace(" ", "").split("+") if part.strip()]
    if not parts:
        return None

    modifiers = []
    keys = []
    for part in parts:
        canonical = MODIFIER_ALIASES.get(part)
        if canonical:
            if canonical not in modifiers:
                modifiers.append(canonical)
            continue

        if use_scancode is True and part not in SCAN_CODES:
            raise ValueError(f"Tecla nao reconhecida no modo scancode: {part}")
        if use_scancode is not True and part not in VK_CODES:
            raise ValueError(f"Tecla nao reconhecida: {part}")
        keys.append(part)

    if not keys:
        raise ValueError(f"Combo sem tecla principal: {raw_combo}")

    return KeyCombo(tuple(modifiers), tuple(keys), "+".join([*modifiers, *keys]))


def send_key_code(code: int, key_up: bool = False, use_scancode: bool = True) -> None:
    flags = KEYEVENTF_KEYUP if key_up else 0
    vk = code
    scan = 0
    if use_scancode:
        flags |= KEYEVENTF_SCANCODE
        vk = 0
        scan = code

    event_union = INPUT_UNION()
    event_union.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    event = INPUT(INPUT_KEYBOARD, event_union)
    sent = SendInput(1, ctypes.byref(event), ctypes.sizeof(event))
    if sent != 1:
        error_code = ctypes.get_last_error()
        error_text = ctypes.FormatError(error_code).strip()
        raise OSError(f"SendInput falhou. Codigo {error_code}: {error_text}")


def key_code(name: str, use_scancode: bool) -> int:
    table = SCAN_CODES if use_scancode else VK_CODES
    if name not in table:
        mode = "scancode" if use_scancode else "virtual-key"
        raise ValueError(f"Tecla nao reconhecida no modo {mode}: {name}")
    return table[name]


def tap_combo_group(
    combos: list[KeyCombo],
    tap_seconds: float,
    modifier_lead_seconds: float,
    use_scancode: bool,
) -> None:
    modifiers = list(combos[0].modifiers)
    modifier_codes = [key_code(name, use_scancode) for name in modifiers]

    for code in modifier_codes:
        send_key_code(code, use_scancode=use_scancode)

    if modifier_codes and modifier_lead_seconds > 0:
        time.sleep(modifier_lead_seconds)

    pressed_keys = []
    for combo in combos:
        for key in combo.keys:
            code = key_code(key, use_scancode)
            send_key_code(code, use_scancode=use_scancode)
            pressed_keys.append(code)

    time.sleep(tap_seconds)

    for code in reversed(pressed_keys):
        send_key_code(code, key_up=True, use_scancode=use_scancode)

    if modifier_codes and modifier_lead_seconds > 0:
        time.sleep(modifier_lead_seconds)

    for code in reversed(modifier_codes):
        send_key_code(code, key_up=True, use_scancode=use_scancode)


def tap_chord(
    combos: list[KeyCombo],
    tap_seconds: float,
    modifier_lead_seconds: float,
    use_scancode: bool,
) -> None:
    groups = {}
    for combo in combos:
        groups.setdefault(combo.modifiers, []).append(combo)

    ordered_groups = sorted(groups.items(), key=lambda item: (len(item[0]), item[0]))
    for _modifiers, group in ordered_groups:
        tap_combo_group(group, tap_seconds, modifier_lead_seconds, use_scancode)
        time.sleep(0.002)


def is_admin() -> bool:
    try:
        return bool(IsUserAnAdmin())
    except OSError:
        return False


def relaunch_as_admin() -> None:
    args = " ".join(f'"{arg}"' for arg in sys.argv)
    result = ShellExecuteW(None, "runas", sys.executable, args, None, 1)
    if result <= 32:
        raise OSError("Nao foi possivel pedir permissao de administrador.")


class MidToKeymapApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("860x720")
        self.minsize(760, 620)
        self.loaded_config = load_config_file()
        playback_config = self.loaded_config["playback"]

        self.midi_path: Path | None = None
        self.notes: list[MidiNote] = []
        self.keymap = dict(self.loaded_config["keymap"])
        self.presets = {name: dict(keymap) for name, keymap in self.loaded_config["presets"].items()}
        self.play_thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.close_event = threading.Event()
        self.playing = False

        self.file_label_var = tk.StringVar(value="Nenhum MIDI selecionado")
        self.status_var = tk.StringVar(value=self.admin_status_text())
        self.stats_var = tk.StringVar(value="Notas: 0 | Mapeadas: 0 | Nao mapeadas: 0")
        self.speed_var = tk.DoubleVar(value=float(playback_config["speed"]))
        self.speed_label_var = tk.StringVar(value=f"{float(playback_config['speed']):.2f}x")
        self.transpose_var = tk.IntVar(value=int(playback_config["transpose"]))
        self.delay_var = tk.DoubleVar(value=float(playback_config["focus_delay_seconds"]))
        self.tap_ms_var = tk.IntVar(value=int(playback_config["tap_ms"]))
        self.modifier_lead_ms_var = tk.IntVar(value=int(playback_config["modifier_lead_ms"]))
        self.use_scancode_var = tk.BooleanVar(value=bool(playback_config["use_scancode"]))
        self.smart_octave_var = tk.BooleanVar(value=bool(playback_config["smart_octave"]))
        self.active_preset_var = tk.StringVar(value=str(self.loaded_config["active_preset"]))
        self.preset_name_var = tk.StringVar(value=str(self.loaded_config["active_preset"]))
        self.note_var = tk.StringVar(value="C4")
        self.combo_var = tk.StringVar(value="a")

        self.create_widgets()
        self.install_config_traces()
        self.refresh_map_table()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.hotkey_thread = threading.Thread(target=self.hotkey_worker, daemon=True)
        self.hotkey_thread.start()

    def admin_status_text(self) -> str:
        if is_admin():
            return "Executando como administrador. Atalhos globais ativos: F8, F9, F10, F11, F12."
        return "Sem administrador. Se o jogo estiver em admin, clique em Reabrir como admin. Atalhos: F8-F12."

    def create_widgets(self) -> None:
        root = ttk.Frame(self, padding=16)
        root.pack(fill="both", expand=True)

        header = ttk.Frame(root)
        header.pack(fill="x")

        title = ttk.Label(header, text=APP_TITLE, font=("Segoe UI", 20, "bold"))
        title.pack(side="left")

        ttk.Button(header, text="Reabrir como admin", command=self.request_admin).pack(side="right")

        ttk.Label(root, textvariable=self.status_var).pack(fill="x", pady=(8, 14))

        hotkeys = ttk.LabelFrame(root, text="Atalhos globais")
        hotkeys.pack(fill="x", pady=(0, 12))
        ttk.Label(
            hotkeys,
            text="F8 Iniciar   |   F9 Pausar/Retomar   |   F10 Parar   |   F11 Reiniciar   |   F12 Emergencia",
        ).pack(anchor="w", padx=10, pady=8)

        file_frame = ttk.LabelFrame(root, text="MIDI")
        file_frame.pack(fill="x")
        ttk.Label(file_frame, textvariable=self.file_label_var).pack(side="left", fill="x", expand=True, padx=10, pady=10)
        ttk.Button(file_frame, text="Selecionar .mid", command=self.select_midi).pack(side="right", padx=10)

        controls = ttk.LabelFrame(root, text="Playback")
        controls.pack(fill="x", pady=12)

        ttk.Button(controls, text="Play", command=self.play).grid(row=0, column=0, padx=8, pady=10, sticky="ew")
        ttk.Button(controls, text="Pausar/Retomar", command=self.toggle_pause).grid(row=0, column=1, padx=8, pady=10, sticky="ew")
        ttk.Button(controls, text="Stop", command=self.stop).grid(row=0, column=2, padx=8, pady=10, sticky="ew")

        ttk.Label(controls, text="Velocidade").grid(row=1, column=0, padx=8, sticky="w")
        ttk.Scale(controls, from_=0.25, to=2.0, variable=self.speed_var).grid(row=1, column=1, columnspan=2, padx=8, sticky="ew")
        ttk.Label(controls, textvariable=self.speed_label_var, width=6).grid(row=1, column=3, padx=8)

        ttk.Label(controls, text="Transpor").grid(row=2, column=0, padx=8, sticky="w")
        ttk.Spinbox(controls, from_=-36, to=36, textvariable=self.transpose_var, width=8, command=self.update_stats).grid(
            row=2, column=1, padx=8, pady=8, sticky="w"
        )
        ttk.Label(controls, text="Delay foco").grid(row=2, column=2, padx=8, sticky="e")
        ttk.Spinbox(controls, from_=0, to=10, increment=0.5, textvariable=self.delay_var, width=8).grid(
            row=2, column=3, padx=8, pady=8, sticky="w"
        )
        ttk.Label(controls, text="Tap ms").grid(row=3, column=0, padx=8, sticky="w")
        ttk.Spinbox(controls, from_=5, to=150, increment=5, textvariable=self.tap_ms_var, width=8).grid(
            row=3, column=1, padx=8, pady=(0, 10), sticky="w"
        )
        ttk.Label(controls, text="Mod lead ms").grid(row=3, column=2, padx=8, sticky="e")
        ttk.Spinbox(controls, from_=0, to=200, increment=5, textvariable=self.modifier_lead_ms_var, width=8).grid(
            row=3, column=3, padx=8, pady=(0, 10), sticky="w"
        )
        ttk.Checkbutton(
            controls,
            text="Usar scancode fisico (melhor para jogos)",
            variable=self.use_scancode_var,
        ).grid(row=4, column=0, columnspan=4, padx=8, pady=(0, 10), sticky="w")
        ttk.Checkbutton(
            controls,
            text="Realocar oitavas fora do mapa",
            variable=self.smart_octave_var,
            command=self.update_stats,
        ).grid(row=5, column=0, columnspan=4, padx=8, pady=(0, 10), sticky="w")

        controls.columnconfigure(1, weight=1)
        controls.columnconfigure(2, weight=1)

        ttk.Label(root, textvariable=self.stats_var).pack(fill="x")

        map_frame = ttk.LabelFrame(root, text="Mapa de teclas")
        map_frame.pack(fill="both", expand=True, pady=(12, 0))

        preset_bar = ttk.Frame(map_frame)
        preset_bar.pack(fill="x", padx=10, pady=(10, 0))
        ttk.Label(preset_bar, text="Preset").pack(side="left")
        self.preset_combo = ttk.Combobox(
            preset_bar,
            textvariable=self.active_preset_var,
            values=self.preset_names(),
            state="readonly",
            width=22,
        )
        self.preset_combo.pack(side="left", padx=(6, 8))
        ttk.Button(preset_bar, text="Aplicar", command=self.apply_selected_preset).pack(side="left")
        ttk.Label(preset_bar, text="Nome").pack(side="left", padx=(18, 0))
        ttk.Entry(preset_bar, textvariable=self.preset_name_var, width=22).pack(side="left", padx=(6, 8))
        ttk.Button(preset_bar, text="Salvar preset", command=self.save_current_as_preset).pack(side="left")
        ttk.Button(preset_bar, text="Excluir preset", command=self.delete_selected_preset).pack(side="left", padx=8)

        toolbar = ttk.Frame(map_frame)
        toolbar.pack(fill="x", padx=10, pady=10)
        ttk.Button(toolbar, text="Carregar mapa", command=self.load_map).pack(side="left")
        ttk.Button(toolbar, text="Salvar mapa", command=self.save_map).pack(side="left", padx=8)
        ttk.Button(toolbar, text="Salvar config", command=lambda: self.save_config(silent=False)).pack(side="left")
        ttk.Button(toolbar, text="Restaurar padrao", command=self.restore_default_map).pack(side="left")
        ttk.Button(toolbar, text="Testar combo", command=self.test_combo).pack(side="right")
        ttk.Button(toolbar, text="Testar mapa", command=self.test_all_keys).pack(side="right", padx=8)

        editor = ttk.Frame(map_frame)
        editor.pack(fill="x", padx=10)
        ttk.Label(editor, text="Nota").pack(side="left")
        ttk.Entry(editor, textvariable=self.note_var, width=8).pack(side="left", padx=(6, 12))
        ttk.Label(editor, text="Tecla/combo").pack(side="left")
        ttk.Entry(editor, textvariable=self.combo_var, width=18).pack(side="left", padx=(6, 12))
        ttk.Button(editor, text="Adicionar/Atualizar", command=self.upsert_mapping).pack(side="left")
        ttk.Button(editor, text="Remover", command=self.remove_mapping).pack(side="left", padx=8)

        table_frame = ttk.Frame(map_frame)
        table_frame.pack(fill="both", expand=True, padx=10, pady=10)
        self.map_table = ttk.Treeview(table_frame, columns=("midi", "note", "combo"), show="headings", selectmode="browse")
        self.map_table.heading("midi", text="MIDI")
        self.map_table.heading("note", text="Nota")
        self.map_table.heading("combo", text="Tecla/combo")
        self.map_table.column("midi", width=70, anchor="center")
        self.map_table.column("note", width=90, anchor="center")
        self.map_table.column("combo", width=240)
        self.map_table.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.map_table.yview)
        scrollbar.pack(side="right", fill="y")
        self.map_table.configure(yscrollcommand=scrollbar.set)
        self.map_table.bind("<<TreeviewSelect>>", self.on_map_select)

    def preset_names(self) -> list[str]:
        priority = ["NTE", "Heartopia"]
        names = [name for name in priority if name in self.presets]
        names.extend(sorted(name for name in self.presets if name not in priority))
        return names

    def refresh_preset_combo(self) -> None:
        self.preset_combo.configure(values=self.preset_names())

    def apply_selected_preset(self) -> None:
        preset_name = self.active_preset_var.get().strip()
        keymap = self.presets.get(preset_name)
        if not keymap:
            messagebox.showerror(APP_TITLE, "Selecione um preset valido.")
            return

        previous_keymap = self.keymap
        self.keymap = dict(keymap)
        try:
            self.validate_keymap()
        except Exception as error:
            self.keymap = previous_keymap
            messagebox.showerror(APP_TITLE, str(error))
            return

        self.preset_name_var.set(preset_name)
        self.refresh_map_table()
        self.update_stats()
        self.save_config()
        self.status_var.set(f"Preset aplicado: {preset_name}.")

    def save_current_as_preset(self) -> None:
        preset_name = self.preset_name_var.get().strip()
        if not preset_name:
            messagebox.showerror(APP_TITLE, "Digite um nome para o preset.")
            return

        self.presets[preset_name] = dict(sorted(self.keymap.items(), key=lambda item: int(item[0])))
        self.active_preset_var.set(preset_name)
        self.refresh_preset_combo()
        self.save_config(silent=False)
        self.status_var.set(f"Preset salvo: {preset_name}.")

    def delete_selected_preset(self) -> None:
        preset_name = self.active_preset_var.get().strip()
        if preset_name in ("NTE", "Heartopia"):
            messagebox.showinfo(APP_TITLE, "Os presets NTE e Heartopia ficam fixos para voce poder voltar neles.")
            return
        if preset_name not in self.presets:
            messagebox.showerror(APP_TITLE, "Selecione um preset salvo para excluir.")
            return

        del self.presets[preset_name]
        fallback = "NTE" if "NTE" in self.presets else self.preset_names()[0]
        self.active_preset_var.set(fallback)
        self.preset_name_var.set(fallback)
        self.refresh_preset_combo()
        self.save_config()
        self.status_var.set(f"Preset excluido: {preset_name}.")

    def install_config_traces(self) -> None:
        for variable in (
            self.speed_var,
            self.transpose_var,
            self.delay_var,
            self.tap_ms_var,
            self.modifier_lead_ms_var,
            self.use_scancode_var,
            self.smart_octave_var,
        ):
            variable.trace_add("write", self.on_config_changed)

    def on_config_changed(self, *_args) -> None:
        self.update_speed_label()
        self.update_stats()
        self.save_config()

    def collect_config(self) -> dict:
        return {
            "version": CONFIG_VERSION,
            "active_preset": self.active_preset_var.get().strip() or "NTE",
            "presets": {
                name: dict(sorted(keymap.items(), key=lambda item: int(item[0])))
                for name, keymap in self.presets.items()
            },
            "playback": {
                "speed": float(self.speed_var.get()),
                "transpose": int(self.transpose_var.get()),
                "focus_delay_seconds": float(self.delay_var.get()),
                "tap_ms": int(self.tap_ms_var.get()),
                "modifier_lead_ms": int(self.modifier_lead_ms_var.get()),
                "use_scancode": bool(self.use_scancode_var.get()),
                "smart_octave": bool(self.smart_octave_var.get()),
            },
            "keymap": dict(sorted(self.keymap.items(), key=lambda item: int(item[0]))),
        }

    def save_config(self, silent: bool = True) -> None:
        try:
            save_config_file(self.collect_config())
            if not silent:
                self.status_var.set(f"Config salva em {CONFIG_FILE.name}.")
        except Exception as error:
            if not silent:
                messagebox.showerror(APP_TITLE, f"Nao foi possivel salvar a config: {error}")

    def request_admin(self) -> None:
        if is_admin():
            messagebox.showinfo(APP_TITLE, "O programa ja esta rodando como administrador.")
            return
        try:
            relaunch_as_admin()
            self.destroy()
        except OSError as error:
            messagebox.showerror(APP_TITLE, str(error))

    def select_midi(self) -> None:
        path = filedialog.askopenfilename(
            title="Selecionar MIDI",
            filetypes=(("MIDI", "*.mid *.midi"), ("Todos os arquivos", "*.*")),
        )
        if not path:
            return

        try:
            self.notes = parse_midi_file(Path(path))
        except Exception as error:
            messagebox.showerror(APP_TITLE, str(error))
            return

        self.midi_path = Path(path)
        duration = max((note.end for note in self.notes), default=0)
        self.file_label_var.set(f"{self.midi_path.name} | {len(self.notes)} notas | {duration:.1f}s")
        self.update_stats()

    def update_speed_label(self, *_args) -> None:
        self.speed_label_var.set(f"{self.speed_var.get():.2f}x")

    def load_map(self) -> None:
        path = filedialog.askopenfilename(
            title="Carregar mapa",
            filetypes=(("Mapa JSON", "*.json"), ("Todos os arquivos", "*.*")),
        )
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if isinstance(data, dict) and "keymap" in data:
                data = data["keymap"]
            self.keymap = normalize_keymap(data)
            if not self.keymap:
                raise ValueError("Mapa JSON vazio ou invalido.")
            self.validate_keymap()
        except Exception as error:
            messagebox.showerror(APP_TITLE, str(error))
            return
        self.preset_name_var.set(Path(path).stem)
        self.refresh_map_table()
        self.update_stats()
        self.save_config()

    def save_map(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Salvar mapa",
            initialfile=DEFAULT_MAP_FILE,
            defaultextension=".json",
            filetypes=(("Mapa JSON", "*.json"), ("Todos os arquivos", "*.*")),
        )
        if not path:
            return
        Path(path).write_text(json.dumps(self.keymap, indent=2, sort_keys=True), encoding="utf-8")

    def restore_default_map(self) -> None:
        self.active_preset_var.set("NTE")
        self.preset_name_var.set("NTE")
        self.keymap = default_nte_map()
        self.refresh_map_table()
        self.update_stats()
        self.save_config()

    def validate_keymap(self) -> None:
        for midi, combo in self.keymap.items():
            int(midi)
            parse_combo(combo, self.use_scancode_var.get())

    def refresh_map_table(self) -> None:
        self.map_table.delete(*self.map_table.get_children())
        for midi_text in sorted(self.keymap, key=lambda item: int(item)):
            midi = int(midi_text)
            self.map_table.insert("", "end", values=(midi, note_name(midi), self.keymap[midi_text]))

    def on_map_select(self, _event=None) -> None:
        selected = self.map_table.selection()
        if not selected:
            return
        midi, note, combo = self.map_table.item(selected[0], "values")
        self.note_var.set(note)
        self.combo_var.set(combo)

    def upsert_mapping(self) -> None:
        try:
            midi = parse_note_or_number(self.note_var.get())
            combo = self.combo_var.get().strip().lower()
            parse_combo(combo, self.use_scancode_var.get())
        except Exception as error:
            messagebox.showerror(APP_TITLE, str(error))
            return
        self.keymap[str(midi)] = combo
        self.refresh_map_table()
        self.update_stats()
        self.save_config()

    def remove_mapping(self) -> None:
        try:
            midi = parse_note_or_number(self.note_var.get())
        except Exception as error:
            messagebox.showerror(APP_TITLE, str(error))
            return
        self.keymap.pop(str(midi), None)
        self.refresh_map_table()
        self.update_stats()
        self.save_config()

    def test_combo(self) -> None:
        try:
            combo = parse_combo(self.combo_var.get(), self.use_scancode_var.get())
            if combo:
                tap_chord(
                    [combo],
                    self.tap_ms_var.get() / 1000,
                    self.modifier_lead_ms_var.get() / 1000,
                    self.use_scancode_var.get(),
                )
        except Exception as error:
            messagebox.showerror(APP_TITLE, str(error))

    def test_all_keys(self) -> None:
        if self.playing:
            messagebox.showwarning(APP_TITLE, "Pare o playback antes de testar o mapa.")
            return

        try:
            self.validate_keymap()
            events = [
                (int(midi), note_name(int(midi)), parse_combo(combo, self.use_scancode_var.get()))
                for midi, combo in sorted(self.keymap.items(), key=lambda item: int(item[0]))
            ]
        except Exception as error:
            messagebox.showerror(APP_TITLE, str(error))
            return

        self.stop_event.clear()
        self.pause_event.clear()
        thread = threading.Thread(target=self.test_all_keys_worker, args=(events,), daemon=True)
        thread.start()

    def test_all_keys_worker(self, events: list[tuple[int, str, KeyCombo | None]]) -> None:
        self.playing = True
        delay = max(0.0, float(self.delay_var.get()))
        tap_seconds = max(0.005, int(self.tap_ms_var.get()) / 1000)
        modifier_lead_seconds = max(0.0, int(self.modifier_lead_ms_var.get()) / 1000)
        use_scancode = bool(self.use_scancode_var.get())

        try:
            self.set_status_threadsafe(f"Teste do mapa comecando em {delay:.1f}s. Foque a janela do jogo agora.")
            end_delay = time.perf_counter() + delay
            while time.perf_counter() < end_delay:
                if self.stop_event.is_set() or self.emergency_stop_pressed():
                    self.set_status_threadsafe(self.admin_status_text())
                    return
                time.sleep(min(0.03, max(0.0, end_delay - time.perf_counter())))

            for index, (_midi, label, combo) in enumerate(events, start=1):
                if self.stop_event.is_set() or self.emergency_stop_pressed():
                    break
                if combo is None:
                    continue
                self.set_status_threadsafe(f"Testando mapa: {label} ({index}/{len(events)})")
                tap_chord([combo], tap_seconds, modifier_lead_seconds, use_scancode)
                time.sleep(0.12)
            self.set_status_threadsafe(self.admin_status_text())
        except Exception as error:
            self.set_status_threadsafe(f"Erro: {error}")
        finally:
            self.playing = False
            self.stop_event.clear()
            self.pause_event.clear()

    def update_stats(self) -> None:
        transpose = self.transpose_var.get()
        mapped = 0
        remapped = 0
        unmapped_notes = set()
        for note in self.notes:
            midi = note.midi + transpose
            resolved = self.resolve_mapped_midi(midi)
            if resolved is not None:
                mapped += 1
                if resolved != midi:
                    remapped += 1
            else:
                unmapped_notes.add(midi)
        self.stats_var.set(
            f"Notas: {len(self.notes)} | Mapeadas: {mapped} | "
            f"Realocadas: {remapped} | Nao mapeadas: {len(unmapped_notes)}"
        )

    def play(self) -> None:
        if self.playing:
            return
        if not self.notes:
            messagebox.showwarning(APP_TITLE, "Selecione um arquivo MIDI primeiro.")
            return

        try:
            self.validate_keymap()
            events = self.build_play_events()
        except Exception as error:
            messagebox.showerror(APP_TITLE, str(error))
            return

        speed = max(0.05, float(self.speed_var.get()))
        delay = max(0.0, float(self.delay_var.get()))
        tap_seconds = max(0.005, int(self.tap_ms_var.get()) / 1000)
        modifier_lead_seconds = max(0.0, int(self.modifier_lead_ms_var.get()) / 1000)
        use_scancode = bool(self.use_scancode_var.get())

        self.stop_event.clear()
        self.pause_event.clear()
        self.play_thread = threading.Thread(
            target=self.playback_worker,
            args=(events, speed, delay, tap_seconds, modifier_lead_seconds, use_scancode),
            daemon=True,
        )
        self.play_thread.start()

    def toggle_pause(self) -> None:
        if not self.playing:
            return
        if self.pause_event.is_set():
            self.pause_event.clear()
            self.status_var.set("Retomando playback.")
        else:
            self.pause_event.set()
            self.status_var.set("Pausado. Clique em Pausar/Retomar para continuar.")

    def stop(self) -> None:
        self.stop_event.set()
        self.pause_event.clear()
        self.status_var.set("Parando...")

    def restart(self) -> None:
        if not self.notes:
            messagebox.showwarning(APP_TITLE, "Selecione um arquivo MIDI primeiro.")
            return

        if not self.playing:
            self.play()
            return

        self.stop_event.set()
        self.pause_event.clear()
        self.status_var.set("Reiniciando...")
        self.after(80, self.play_when_stopped)

    def play_when_stopped(self) -> None:
        if self.playing:
            self.after(80, self.play_when_stopped)
            return
        self.play()

    def hotkey_worker(self) -> None:
        hotkeys = {
            HOTKEY_PLAY_VK: self.play,
            HOTKEY_PAUSE_VK: self.toggle_pause,
            HOTKEY_STOP_VK: self.stop,
            HOTKEY_RESTART_VK: self.restart,
            HOTKEY_EMERGENCY_STOP_VK: self.stop,
        }
        was_down = {vk: False for vk in hotkeys}

        while not self.close_event.is_set():
            for vk, action in hotkeys.items():
                is_down = bool(GetAsyncKeyState(vk) & 0x8000)
                if is_down and not was_down[vk]:
                    self.after(0, action)
                was_down[vk] = is_down
            time.sleep(0.03)

    def close(self) -> None:
        self.save_config()
        self.close_event.set()
        self.stop_event.set()
        self.pause_event.clear()
        self.destroy()

    def playback_worker(
        self,
        events: list[tuple[float, list[KeyCombo]]],
        speed: float,
        delay: float,
        tap_seconds: float,
        modifier_lead_seconds: float,
        use_scancode: bool,
    ) -> None:
        self.playing = True
        self.set_status_threadsafe(f"Comecando em {delay:.1f}s. Foque a janela do jogo agora.")
        time.sleep(delay)

        try:
            start_time = time.perf_counter()
            paused_total = 0.0
            pause_started = None

            for event_time, combos in events:
                if self.stop_event.is_set() or self.emergency_stop_pressed():
                    break

                while self.pause_event.is_set():
                    if pause_started is None:
                        pause_started = time.perf_counter()
                    if self.stop_event.is_set() or self.emergency_stop_pressed():
                        break
                    time.sleep(0.03)

                if pause_started is not None:
                    paused_total += time.perf_counter() - pause_started
                    pause_started = None

                target = start_time + event_time / speed + paused_total
                while time.perf_counter() < target:
                    if self.stop_event.is_set() or self.emergency_stop_pressed():
                        break
                    remaining = max(0.0, target - time.perf_counter())
                    time.sleep(min(0.01, remaining))

                if self.stop_event.is_set() or self.emergency_stop_pressed():
                    break

                tap_chord(combos, tap_seconds, modifier_lead_seconds, use_scancode)

            self.set_status_threadsafe(self.admin_status_text())
        except Exception as error:
            self.set_status_threadsafe(f"Erro: {error}")
        finally:
            self.playing = False
            self.stop_event.clear()
            self.pause_event.clear()

    def build_play_events(self) -> list[tuple[float, list[KeyCombo]]]:
        transpose = self.transpose_var.get()
        grouped = {}

        for note in self.notes:
            midi = note.midi + transpose
            mapped_midi = self.resolve_mapped_midi(midi)
            combo_text = self.keymap.get(str(mapped_midi)) if mapped_midi is not None else None
            if not combo_text:
                continue
            combo = parse_combo(combo_text, self.use_scancode_var.get())
            if not combo:
                continue
            bucket = round(note.start, 3)
            grouped.setdefault(bucket, []).append(combo)

        events = []
        for event_time in sorted(grouped):
            unique = {}
            for combo in grouped[event_time]:
                unique[combo.label] = combo
            events.append((event_time, list(unique.values())))

        if not events:
            raise ValueError("Nenhuma nota do MIDI encontrou tecla no mapa. Tente transpor ou editar o mapa.")

        return events

    def resolve_mapped_midi(self, midi: int) -> int | None:
        if str(midi) in self.keymap:
            return midi

        if not self.smart_octave_var.get():
            return None

        mapped_notes = sorted(int(value) for value in self.keymap)
        same_pitch_class = [value for value in mapped_notes if value % 12 == midi % 12]
        if same_pitch_class:
            return min(same_pitch_class, key=lambda value: (abs(value - midi), value))

        if mapped_notes:
            return min(mapped_notes, key=lambda value: (abs(value - midi), value))

        return None

    def emergency_stop_pressed(self) -> bool:
        return bool(GetAsyncKeyState(HOTKEY_EMERGENCY_STOP_VK) & 0x8000)

    def set_status_threadsafe(self, text: str) -> None:
        self.after(0, self.status_var.set, text)


def parse_note_or_number(value: str) -> int:
    value = value.strip()
    if value.isdigit() or (value.startswith("-") and value[1:].isdigit()):
        midi = int(value)
    else:
        midi = parse_note_name(value)

    if not 0 <= midi <= 127:
        raise ValueError("A nota MIDI precisa estar entre 0 e 127.")
    return midi


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("Este programa usa SendInput e precisa rodar no Windows.")
    app = MidToKeymapApp()
    app.mainloop()
