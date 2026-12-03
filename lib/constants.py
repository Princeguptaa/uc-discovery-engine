"""
Shared constants, colour-blind-safe palette, schema enums, and UI tokens.
"""

APP_TITLE = "Urban Company Repeat-Booking Discovery Engine"
APP_SHORT_TITLE = "UC Repeat-Booking Discovery"
FOOTER_TEXT = "Research tool. Not affiliated with Urban Company."

NAV_VIEWS = [
    "Overview",
    "Bias Panel",
    "Return vs Lapse",
    "Categories",
    "Evidence Browser",
    "Ask the Data",
    "Try It",
    "Method and Quality",
]

SMALL_SAMPLE_THRESHOLD = 30
EVIDENCE_PAGE_SIZE = 25
EVIDENCE_ID_PATTERN = r"^U\d{5}$"

# Okabe-Ito colour-blind-safe palette
PALETTE = {
    "blue": "#0072B2",
    "sky": "#56B4E9",
    "teal": "#009E73",
    "orange": "#E69F00",
    "vermilion": "#D55E00",
    "purple": "#CC79A7",
    "yellow": "#F0E442",
    "slate": "#64748B",
}

PALETTE_SEQUENCE = [
    PALETTE["blue"],
    PALETTE["vermilion"],
    PALETTE["teal"],
    PALETTE["orange"],
    PALETTE["sky"],
    PALETTE["purple"],
    PALETTE["slate"],
]

REPEAT_SIGNAL_COLORS = {
    "Will use again or used again": PALETTE["teal"],
    "Will not use again": PALETTE["vermilion"],
    "Switched to a local provider or another app": PALETTE["orange"],
    "Unclear or not about repeat use": PALETTE["slate"],
}

OUTCOME_COLORS = {
    "Good": PALETTE["teal"],
    "Mixed": PALETTE["orange"],
    "Bad": PALETTE["vermilion"],
    "Not stated": PALETTE["slate"],
}

NEED_TYPE_COLORS = {
    "Recurring and planned": PALETTE["blue"],
    "Episodic and reactive": PALETTE["orange"],
    "Unclear": PALETTE["slate"],
}

CATEGORIES = [
    "AC or appliance repair",
    "Home, bathroom or sofa cleaning",
    "Salon or beauty",
    "Plumbing, electrical or carpentry",
    "Pest control or painting",
    "Other or unclear",
]

REPEAT_SIGNALS = [
    "Will use again or used again",
    "Will not use again",
    "Switched to a local provider or another app",
    "Unclear or not about repeat use",
]

EXPLICIT_REPEAT_SIGNALS = (
    "Will use again or used again",
    "Will not use again",
    "Switched to a local provider or another app",
)

LAPSE_OR_SWITCH_SIGNALS = (
    "Will not use again",
    "Switched to a local provider or another app",
)

RETURN_SIGNAL = "Will use again or used again"
UNCLEAR_REPEAT_SIGNAL = "Unclear or not about repeat use"

MAIN_REASONS = [
    "Price compared with local",
    "Trust or safety",
    "Quality not consistent",
    "Easy and convenient",
    "Need does not come back often",
    "Bad experience this time",
    "Not stated",
]

SERVICE_OUTCOMES = ["Good", "Mixed", "Bad", "Not stated"]

ISSUE_TYPES = [
    "Professional skill or quality",
    "Late or no-show",
    "Price or extra charges",
    "Redo or same problem came back",
    "Support or refund",
    "App or booking friction",
    "Other",
    "None",
]

ALTERNATIVES = ["Local provider", "Neighbour or family", "Other app", "None"]

NEED_TYPES = ["Recurring and planned", "Episodic and reactive", "Unclear"]

AI_GATE_MIN_AGREEMENT = 0.75

