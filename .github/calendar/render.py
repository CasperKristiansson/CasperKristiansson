"""Generate the profile calendar from complete UTC days. Standard library only."""

import json
import os
from datetime import date, datetime, timedelta, timezone
from urllib.request import Request, urlopen

DAY = timedelta(days=1)
COLORS = {
    "NONE": "#ebedf0",
    "FIRST_QUARTILE": "#9be9a8",
    "SECOND_QUARTILE": "#40c463",
    "THIRD_QUARTILE": "#30a14e",
    "FOURTH_QUARTILE": "#216e39",
}
QUERY = """
query Calendar($from: DateTime!, $to: DateTime!) {
  user(login: "CasperKristiansson") {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}
"""


def first_sunday(today):
    """Align the year-ago date to the preceding Sunday, including leap years."""
    try:
        anniversary = today.replace(year=today.year - 1)
    except ValueError:  # February 29
        anniversary = date(today.year - 1, 3, 1)
    return anniversary - DAY * ((anniversary.weekday() + 1) % 7)


def fetch_days(start, stop):
    variables = {"from": f"{start}T00:00:00Z", "to": f"{stop - DAY}T23:59:59Z"}
    request = Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        },
    )
    with urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise ValueError("GitHub contribution query failed")
    calendar = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return [day for week in calendar["weeks"] for day in week["contributionDays"]]


def load_calendar(today, fetch=fetch_days):
    start = first_sunday(today)
    days = []
    # GitHub assigns color levels relative to each query window. Keep four-week
    # blocks so one busy month does not wash out the rest of the calendar.
    while start < today:
        stop = min(start + 28 * DAY, today)
        rows = fetch(start, stop)
        if len(rows) != (stop - start).days:
            raise ValueError("Incomplete contribution calendar")
        for i, row in enumerate(rows):
            if row["date"] != (start + i * DAY).isoformat():
                raise ValueError("Unexpected or duplicate contribution date")
            count = row["contributionCount"]
            if type(count) is not int or count < 0:
                raise ValueError("Invalid daily count")
            days.append((count, COLORS[row["contributionLevel"]]))
        start = stop
    if not any(count for count, _ in days):
        raise ValueError("Refusing to overwrite the calendar with an empty year")
    return days


def statistics(days):
    current = best = peak = total = 0
    for count, _ in days:
        current = current + 1 if count else 0
        best = max(best, current)
        total += count
        peak = max(peak, count)
    return current, best, peak, total / len(days)


def column(index, count, peak, color):
    # Project the week and weekday axes along opposing diagonals. The base
    # stays fixed while the top rises by up to 24 pixels.
    week, weekday = divmod(index, 7)
    x = 48 + 6.8 * (week - weekday)
    y = 24 + 4 * (week + weekday)
    h = round(24 * count / peak, 2)
    return (
        f'<g transform="translate({x:.1f} {y})" fill="{color}">'
        f'<path d="M0 -{h}l6.8 -4 6.8 4 -6.8 4Z"/>'
        f'<path class="left" d="M0 -{h}l6.8 4V4L0 0Z"/>'
        f'<path class="right" d="M13.6 -{h}l-6.8 4V4L13.6 0Z"/></g>'
    )


# Small line icons drawn in a 16-pixel grid.
ICONS = {
    "calendar": "M2 3H14V14H2ZM2 6H14M5 1V4M11 1V4M5 9H6M9 9H10M5 11.5H6",
    "streak": "M7 3H15V13H7ZM4 4V12M1 6V10",
    "fire": "M9 1C3 5 9 7 6 9Q4 10 3 7C-2 17 15 18 13 9C12 6 10 6 9 1Z",
    "best": "M8 1V15M1 8H15M3 3L13 13M13 3L3 13",
    "daily": "M1 8H4M12 8H15M4 8a4 4 0 1 0 8 0a4 4 0 1 0 -8 0",
    "peak": "M8 9V2M5 5L8 2L11 5M1 12H2M5 12H6M10 12H11M14 12H15",
    "average": "M8 1V5M6 3L8 5L10 3M8 15V11M6 13L8 11L10 13M1 8H2M5 8H6M10 8H11M14 8H15",
}


def label(icon, x, y, text, heading=False):
    color = "#0366d6" if heading else "#777"
    size = 16 if icon == "calendar" else 14
    return (
        f'<g transform="translate({x} {y})">'
        f'<path d="{ICONS[icon]}" fill="none" stroke="#959da5" stroke-width="1.5" '
        f'stroke-linejoin="round" stroke-linecap="round"/>'
        f'<text x="24" y="13" fill="{color}" font-size="{size}">{text}</text></g>'
    )


def render(days):
    current, best, peak, average = statistics(days)
    elements = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="330" '
        'viewBox="0 0 480 330" role="img" aria-labelledby="title description">',
        '<title id="title">Contributions calendar</title>',
        f'<desc id="description">Current streak {current} days, best streak {best} days. '
        f'Highest daily contributions {peak}, average {average:.2f}.</desc>',
        '<defs>',
        '<filter id="shade1"><feComponentTransfer>',
        *[f'<feFunc{c} type="linear" slope="0.6"/>' for c in "RGB"],
        '</feComponentTransfer></filter>',
        '<filter id="shade2"><feComponentTransfer>',
        *[f'<feFunc{c} type="linear" slope="0.2"/>' for c in "RGB"],
        '</feComponentTransfer></filter></defs>',
        '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}'
        '.left{filter:url(#shade1)}.right{filter:url(#shade2)}</style>',
        label("calendar", 13, 9, "Contributions calendar", True),
        label("streak", 253, 37, "Commits streaks", True),
        label("fire", 253, 56, f"Current streak {current} days"),
        label("best", 253, 75, f"Best streak {best} days"),
        label("daily", 253, 100, "Commits per day", True),
        label("peak", 253, 119, f"Highest in a day at {peak}"),
        label("average", 253, 138, f"Average per day at ~{average:.2f}"),
        '<g transform="translate(0 30)">',
    ]
    elements.extend(column(i, count, peak, color) for i, (count, color) in enumerate(days))
    return "\n".join([*elements, "</g>", "</svg>", ""])


if __name__ == "__main__":
    today = datetime.now(timezone.utc).date()
    print(render(load_calendar(today)), end="")
