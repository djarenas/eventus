"""
Draws four examples of combining objects into a CohortTimeline.

    python figures/combine_into_timeline.py
"""
from pathlib import Path

from drawing_utils import EPISODES, EVENTS, INK, LINE, PERIODS, SOFT, Drawing

figure = Drawing(
    1120, 760, "Four examples of combining objects into a CohortTimeline"
)


def name(words, color):
    return f"<tspan fill='{color}' font-weight='bold'>{words}</tspan>"


periods = name("AnalysisPeriods", PERIODS)
episodes = name("Episodes", EPISODES)
events = name("Events", EVENTS)


def panel(x, y, combined, question, example, analyzer, entities):
    """One example. Each entity is (period, episodes, events, others)."""
    figure.box(x, y, 520, 320, LINE, "#FBFCFC", 1.5)
    figure.text(x + 22, y + 36, " + ".join(combined), 18)
    figure.text(x + 22, y + 66, question, 17, INK, bold=True)
    figure.text(x + 22, y + 90, example, 15, SOFT)
    for i, (period, bars, dots, others) in enumerate(entities):
        line = y + 134 + 52 * i
        figure.period(x + period[0], x + period[1], line)
        figure.time_line(x + 22, x + 498, line)
        for start, end in bars:
            figure.episode(x + start, x + end, line)
        for day in dots:
            figure.event(x + day, line)
        for day in others:
            figure.other_event(x + day, line)
    figure.code(x + 22, y + 296, analyzer, 14, SOFT)


figure.text(
    30, 48, "CohortTimeline: lined up for each entity", 24, INK, bold=True
)

panel(
    30, 70, [periods, episodes],
    "How much of the period was covered?",
    "Insurance coverage from age 18 to 21",
    "CohortTimelineEpisodeAnalyzer",
    [
        ((50, 330), [(70, 210), (250, 315)], [], []),
        ((130, 410), [(130, 410)], [], []),
        ((200, 480), [(220, 290)], [], []),
    ],
)

YEAR = (60, 460)  # the same period for every entity

panel(
    570, 70, [periods, events],
    "How many, and when?",
    "Emergency department visits in 2022",
    "CohortTimelineEventAnalyzer",
    [
        (YEAR, [], [100, 135, 300], []),
        (YEAR, [], [390], []),
        (YEAR, [], [90, 180, 270, 350, 430], []),
    ],
)
panel(
    30, 410, [periods, episodes, events],
    "Before, during, between, or after?",
    "Falls around nursing home stays",
    "EpisodeEventInteractionAnalyzer",
    [
        (YEAR, [(130, 230), (310, 400)], [90, 180, 270], []),
        (YEAR, [(100, 250)], [140, 210, 380], []),
        (YEAR, [(240, 420)], [330], []),
    ],
)
panel(
    570, 410, [periods, events, events],
    "Do they happen close together?",
    "Infections and heart attacks",
    "EventCoOccurrenceAnalyzer",
    [
        (YEAR, [], [110, 320], [145, 352]),
        (YEAR, [], [230], [262]),
        (YEAR, [], [90], [400]),
    ],
)

figure.save(Path(__file__))
