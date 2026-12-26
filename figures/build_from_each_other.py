"""
Draws how Events, Episodes, and AnalysisPeriods are built from each other.

    python figures/build_from_each_other.py
"""
from pathlib import Path

from drawing_utils import EPISODES, EVENTS, PERIODS, SOFT, Drawing

figure = Drawing(
    1120, 660,
    "How Events, Episodes, and AnalysisPeriods are built from each other",
)


def label(x, y, method, meaning, anchor="start"):
    figure.code(x, y, f"{method}()", anchor=anchor)
    figure.text(x, y + 21, meaning, 15, SOFT, anchor=anchor)


# Events
figure.box(30, 30, 300, 160, EVENTS, "#FDF6F0")
figure.text(50, 66, "Events", 24, EVENTS, bold=True)
figure.text(50, 92, "one date: a visit, a failure", color=SOFT)
figure.time_line(50, 310, 150)
for x in (85, 160, 275):
    figure.event(x, 150)

# Episodes
figure.box(790, 30, 300, 160, EPISODES, "#F0F8FA")
figure.text(810, 66, "Episodes", 24, EPISODES, bold=True)
figure.text(810, 92, "a start and an end: a stay", color=SOFT)
figure.time_line(810, 1070, 150)
for x1, x2 in ((830, 895), (930, 955), (985, 1050)):
    figure.episode(x1, x2, 150)

# AnalysisPeriods
figure.box(400, 330, 320, 160, PERIODS, "#F6F4FB")
figure.text(420, 366, "AnalysisPeriods", 24, PERIODS, bold=True)
figure.text(420, 392, "one per entity, with its own dates", color=SOFT)
figure.time_line(420, 700, 450)
figure.period(480, 640, 450)

# Between Events and Episodes
figure.arrow("M330 78 H786", EVENTS)
label(560, 47, "construct_from_events", "each event plus a length", "middle")
figure.arrow("M790 146 H334", EPISODES)
label(
    560, 170, "construct_from_episodes", "the start or the end of each",
    "middle",
)

# Into AnalysisPeriods
figure.arrow("M180 190 V410 H396", EVENTS)
label(194, 262, "construct_from_events", "counted from one event per entity")
figure.arrow("M940 190 V410 H724", EPISODES)
label(926, 262, "construct_from_episodes", "first start to last end", "end")

figure.pill(480, 592, "a calendar")
figure.arrow("M480 592 V494", SOFT)
label(
    466, 538, "construct_from_calendar", "the same dates for every entity",
    "end",
)
figure.pill(640, 592, "birth dates")
figure.arrow("M640 592 V494", SOFT)
label(
    654, 538, "construct_from_age_window",
    "a birth is an event: ages 18 to 21",
)

figure.save(Path(__file__))
