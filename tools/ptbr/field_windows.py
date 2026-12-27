#!/usr/bin/env python3
"""Which window each field message (a/0/0/3) opens in, read from the field scripts.

A zone's scripts (a/0/5/7) print the lines of the zone's own bank with commands
that name the line; each command has a window of its own (aletheia, src/game/ov021/
scrcmd_msgwin.c and field_msgbg.c).  A line number held in a variable is only
known while the game runs; such a line keeps the usual window, the balloon.
"""

from collections import defaultdict, namedtuple
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import scene_walks as scenes  # noqa: E402

Window = namedtuple("Window", "width rows font source")

BALLOON = Window(232, 2, 0, "field message box: 30 tiles, x 8")
SIGN = Window(223, 2, 0, "field sign: 28 tiles, x 1")
SIGN_FONT_4 = Window(223, 2, 4, "field sign: 28 tiles, x 1, font 4")
SMALL = Window(248, 0, 0, "field box that grows with its text, up to the screen's edge")

PREFIX = "SCRCMD_MSGWIN_Cmd"
OWN_BANK = 0x400
FIRST_VARIABLE = 0x4000
ZONE_SIZE = 48
ZONE_SCRIPT_FILE = 3    # u16 index in a zone's record
ZONE_TEXT_BANK = 5

# Command: (window, the arguments that name a line).
OWN_BANK_COMMANDS = {
    "InfoSysWinMsg": (BALLOON, (0,)),
    "InfoSysWinMsgNow": (BALLOON, (0,)),
    "PlainWinMsg": (BALLOON, (0,)),
    "PlainWinMsgFrame1": (BALLOON, (0,)),
    "BgWinMsg": (SIGN, (0,)),
    "BgWinMsgFont": (SIGN_FONT_4, (0,)),
    "AddSubWinMsg": (SMALL, (0,)),
}
# These name the bank first.
BALLOON_COMMANDS = {
    "BalloonWinMsg": (1,),
    "BalloonWinMsgTarget": (1,),
    "BalloonWinMsgGender": (1, 2),
    "BalloonWinMsgSkipArg": (1, 2),
}

# The scripts every zone shares: file of a/0/5/7 -> bank of a/0/0/3
# (d_021701A8, read by SCRIPT_SYS_GetScriptFileId in ov010/script_sys.c).
SHARED_SCRIPTS = {
    854: 158, 855: 346, 856: 426, 857: 302, 858: 260, 859: 347, 860: 425, 861: 8,
    862: 283, 863: 158, 864: 283, 865: 158, 866: 158, 867: 280, 868: 314, 869: 470,
    870: 471, 871: 424, 872: 263, 873: 155, 874: 158, 875: 10, 876: 257, 877: 285,
    878: 313, 879: 284, 880: 421, 881: 282, 882: 9, 883: 159, 884: 281, 885: 315,
    886: 348, 887: 464, 888: 261, 889: 264, 890: 461, 891: 316, 892: 286, 893: 422,
    894: 0, 895: 427, 896: 469, 897: 158, 898: 462,
}


def script_banks(zone_records):
    """{script file: the banks its lines come from}"""
    banks = defaultdict(set)
    for start in range(0, len(zone_records) - ZONE_SIZE + 1, ZONE_SIZE):
        record = struct.unpack_from("<24H", zone_records, start)
        banks[record[ZONE_SCRIPT_FILE]].add(record[ZONE_TEXT_BANK])
    for script_file, bank in SHARED_SCRIPTS.items():
        banks[script_file].add(bank)
    return banks


def printed_lines(name, args, own_banks):
    """(bank, line, window) of every line a message command can print."""
    if name in OWN_BANK_COMMANDS:
        window, places = OWN_BANK_COMMANDS[name]
        banks = own_banks
    elif name in BALLOON_COMMANDS:
        window, places = BALLOON, BALLOON_COMMANDS[name]
        banks = own_banks if args[0] == OWN_BANK else (args[0],)
    else:
        return
    for place in places:
        if args[place] < FIRST_VARIABLE:
            for bank in banks:
                yield bank, args[place], window


def field_windows(zone_records, scripts):
    """{(bank, line): the windows that show it}, from the zone table and {file: bytes}."""
    windows = defaultdict(set)
    banks = script_banks(zone_records)
    for script_file, code in scripts.items():
        for start in scenes.entries(code):
            commands, _ = scenes.decode(code, start)
            for number, args, _ in commands.values():
                name = scenes.NAME[number].removeprefix(PREFIX)
                for bank, line, window in printed_lines(name, args, banks[script_file]):
                    windows[bank, line].add(window)
    return windows
