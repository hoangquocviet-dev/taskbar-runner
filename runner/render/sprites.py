"""100% original pixel-art sprite matrices for Taskbar Runner (zero third-party IP)."""

from __future__ import annotations

from typing import Dict, List

# 12x12 pixel art matrices — '.' means transparent

CAT_PALETTE: Dict[str, str] = {
    "O": "#2B1B17",  # Outline dark espresso
    "G": "#F59E42",  # Warm ginger fur
    "L": "#FCD39D",  # Cream belly/muzzle
    "P": "#F472B6",  # Pink inner ear / nose
    "E": "#1E293B",  # Eye
    "W": "#FFFFFF",  # Eye glint / scarf highlight
    "R": "#EF4444",  # Tiny red collar
}

CAT_RUN_1: List[str] = [
    ".OO......OO.",
    "OGPO....OPGO",
    "OGGGOOOOGGGO",
    "OGGGGGGGGGGO",
    "OGEWGGGGWEGO",
    "OGGLLPPLLGGO",
    ".OORRRRRROO.",
    "..OGGLLGGO..",
    ".OGGGGGGGGO.",
    "OOGG.GG.GG..",
    "..OO....OO..",
    "............",
]

CAT_RUN_2: List[str] = [
    ".OO......OO.",
    "OGPO....OPGO",
    "OGGGOOOOGGGO",
    "OGGGGGGGGGGO",
    "OGEWGGGGWEGO",
    "OGGLLPPLLGGO",
    ".OORRRRRROO.",
    "..OGGLLGGO..",
    ".OGGGGGGGGO.",
    ".O.GG..GG.O.",
    "...OO..OO...",
    "............",
]

CAT_JUMP: List[str] = [
    ".OO......OO.",
    "OGPO....OPGO",
    "OGGGOOOOGGGO",
    "OGGGGGGGGGGO",
    "OGEWGGGGWEGO",
    "OGGLLPPLLGGO",
    ".OORRRRRROO.",
    ".OGGGLLGGGO.",
    "OGG.GGGG.GGO",
    "OO..O..O..OO",
    "............",
    "............",
]

CAT_NAP: List[str] = [
    "............",
    "............",
    "............",
    "..OO....OO..",
    ".OGPO..OPGO.",
    ".OGGOOOOGGO.",
    "OGGGGGGGGGGO",
    "OGEEGGGGEEGO",
    "OGGLLPPLLGGO",
    "OGGGLLLLGGGO",
    ".OOOOOOOOOO.",
    "............",
]

DEV_PALETTE: Dict[str, str] = {
    "O": "#0F172A",  # Outline navy
    "H": "#38BDF8",  # Cyan hoodie
    "D": "#0284C7",  # Hoodie shadow
    "S": "#FDBA74",  # Skin tone
    "K": "#1E293B",  # Hair / glasses frame
    "G": "#E0F2FE",  # Glasses lens glint
    "P": "#334155",  # Pants
    "W": "#F8FAFC",  # Sneakers
}

DEV_RUN_1: List[str] = [
    "...OOOOOO...",
    "..OKKKKKKO..",
    ".OKKSSSSKKO.",
    ".OKGOKKGOKO.",
    "..OSSSSSSO..",
    "..OHHHHHHO..",
    ".OHHDHHDHHO.",
    ".OSSHHDHSSO.",
    "..OPPPPPPO..",
    "..OPP..PPO..",
    ".OWW....WWO.",
    "............",
]

DEV_RUN_2: List[str] = [
    "...OOOOOO...",
    "..OKKKKKKO..",
    ".OKKSSSSKKO.",
    ".OKGOKKGOKO.",
    "..OSSSSSSO..",
    "..OHHHHHHO..",
    ".OHHDHHDHHO.",
    "..OSHHDHSO..",
    "..OPPPPPPO..",
    "...PP..PP...",
    "...WW..WW...",
    "............",
]

DEV_JUMP: List[str] = [
    "...OOOOOO...",
    "..OKKKKKKO..",
    ".OKKSSSSKKO.",
    ".OKGOKKGOKO.",
    "..OSSSSSSO..",
    ".OSHHHHHHSO.",
    "O.OHHDHHHO.O",
    "..OHHHHHHO..",
    "..OPPPPPPO..",
    ".OPP....PPO.",
    ".OWW....WWO.",
    "............",
]

DEV_NAP: List[str] = [
    "............",
    "............",
    "...OOOOOO...",
    "..OKKKKKKO..",
    ".OKKSSSSKKO.",
    ".OKKKSSKKKO.",
    "..OSSSSSSO..",
    ".OHHHHHHHHO.",
    ".OHHDDDDHHO.",
    ".OPPPPPPPPO.",
    "..OOOOOOOO..",
    "............",
]

# Enemy 1: Pixel Bug (10x9)
BUG_PALETTE: Dict[str, str] = {
    "O": "#1E1B4B",
    "B": "#A855F7",
    "L": "#E879F9",
    "W": "#FFFFFF",
    "R": "#F43F5E",
}

BUG_SPRITE_1: List[str] = [
    ".O......O.",
    "..O.OO.O..",
    ".OOBBBBOO.",
    "OBLBBBBLBO",
    "OBWOBBOWBO",
    "OBBBRRBBBO",
    ".OOOOOOOO.",
    "O..O..O..O",
    "..........",
]

BUG_SPRITE_2: List[str] = [
    "..O....O..",
    "..O.OO.O..",
    ".OOBBBBOO.",
    "OBLBBBBLBO",
    "OBWOBBOWBO",
    "OBBBRRBBBO",
    ".OOOOOOOO.",
    ".O..OO..O.",
    "..........",
]

# Enemy 2: Deadline Alarm Clock (10x9)
DEADLINE_PALETTE: Dict[str, str] = {
    "O": "#450A0A",
    "R": "#EF4444",
    "W": "#FEF2F2",
    "Y": "#FACC15",
    "K": "#18181B",
}

DEADLINE_SPRITE_1: List[str] = [
    ".YY....YY.",
    "YOO.OO.OOY",
    ".ORRRRRRO.",
    "ORWWWKWWRO",
    "ORWWWKWWRO",
    "ORWWWKWWRO",
    ".ORRRRRRO.",
    "..O....O..",
    "..........",
]

DEADLINE_SPRITE_2: List[str] = [
    "YY......YY",
    ".OO.OO.OO.",
    ".ORRRRRRO.",
    "ORWWWWWWRO",
    "ORWKKKWWRO",
    "ORWWWWWWRO",
    ".ORRRRRRO.",
    ".O......O.",
    "..........",
]
