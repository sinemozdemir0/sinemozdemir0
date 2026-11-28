import os
import json
import urllib.request
from datetime import date
from pathlib import Path
from collections import deque

USERNAME = "sinemozdemir0"

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            weekday
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

request = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps({
        "query": QUERY,
        "variables": {"login": USERNAME}
    }).encode(),
    headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "Content-Type": "application/json",
        "User-Agent": "Contribution-Snake"
    }
)

with urllib.request.urlopen(request, timeout=30) as response:
    result = json.load(response)

calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
weeks = calendar["weeks"]

levels = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4
}

W = len(weeks)
H = 7

days = {}

for x, week in enumerate(weeks):
    for day in week["contributionDays"]:
        days[(x, day["weekday"])] = day

foods = {
    p for p, d in days.items()
    if d["contributionCount"] > 0
}

def neighbors(p):
    x, y = p
    for dx, dy in [(1,0), (0,1), (-1,0), (0,-1)]:
        nx, ny = x + dx, y + dy
        if 0 <= nx < W and 0 <= ny < H:
            yield nx, ny

def find_path(start, goal, blocked):
    queue = deque([(start, [])])
    seen = {start}

    while queue:
        point, path = queue.popleft()

        if point == goal:
            return path

        for nxt in neighbors(point):
            if nxt not in seen and nxt not in blocked:
                seen.add(nxt)
                queue.append((nxt, path + [nxt]))

    return None

def simulate(route=None):
    remaining = set(foods)
    snake = [(0, 0)]
    remaining.discard(snake[0])
    frames = [(snake[:], remaining.copy())]

    if route is not None:
        for nxt in route:
            if nxt in snake:
                raise RuntimeError("Collision")

            snake.insert(0, nxt)

            if nxt in remaining:
                remaining.remove(nxt)
            else:
                snake.pop()

            frames.append((snake[:], remaining.copy()))

            if not remaining:
                break

        return frames if not remaining else None

    visited = set()

    for _ in range(3000):
        if not remaining:
            return frames

        state = (tuple(snake), frozenset(remaining))

        if state in visited:
            return None

        visited.add(state)

        routes = []

        for target in remaining:
            path = find_path(
                snake[0],
                target,
                set(snake[1:])
            )

            if path:
                routes.append(path)

        if not routes:
            return None

        nxt = min(routes, key=len)[0]

        if nxt in snake:
            return None

        snake.insert(0, nxt)

        if nxt in remaining:
            remaining.remove(nxt)
        else:
            snake.pop()

        frames.append((snake[:], remaining.copy()))

    return None

frames = simulate()

if frames is None:
    # Guaranteed collision-free fallback.
    route = []

    for x in range(W):
        rows = range(H) if x % 2 == 0 else range(H-1, -1, -1)

        for y in rows:
            route.append((x, y))

    frames = simulate(route[1:])

assert frames is not None
assert not frames[-1][1]

for snake, remaining in frames:
    assert len(snake) == len(set(snake))

frames = [frames[0]] * 12 + frames + [frames[-1]] * 8

STEP = 12
LEFT = 34
TOP = 24

WIDTH = LEFT + W * STEP + 8
HEIGHT = 130

DURATION = len(frames) * 0.12

def position(p):
    return LEFT + p[0] * STEP, TOP + p[1] * STEP

def render(theme):
    if theme == "dark":
        palette = [
            "#21262D",
            "#401424",
            "#681C35",
            "#9C3D56",
            "#D38CA4"
        ]
        label = "#B9A0AA"
        head = "#F3C7D8"
        body = "#B45A78"
    else:
        palette = [
            "#EBEDF0",
            "#F0CDD9",
            "#C77D96",
            "#9C3D56",
            "#681C35"
        ]
        label = "#777777"
        head = "#35101D"
        body = "#8B2942"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}">'
    ]

    # Month labels
    last_month = None

    for x, week in enumerate(weeks):
        d = date.fromisoformat(
            week["contributionDays"][0]["date"]
        )

        month = d.strftime("%b")

        if month != last_month:
            svg.append(
                f'<text x="{LEFT+x*STEP}" y="13" '
                f'font-size="10" fill="{label}" '
                f'font-family="Arial">{month}</text>'
            )
            last_month = month

    # Weekday labels
    for y, name in [(1,"Mon"), (3,"Wed"), (5,"Fri")]:
        svg.append(
            f'<text x="0" y="{TOP+y*STEP+8}" '
            f'font-size="9" fill="{label}" '
            f'font-family="Arial">{name}</text>'
        )

    # Contribution cells
    for p, day in days.items():
        x, y = position(p)
        level = levels[day["contributionLevel"]]

        svg.append(
            f'<rect x="{x}" y="{y}" width="10" '
            f'height="10" rx="1.5" fill="{palette[0]}"/>'
        )

        if level == 0:
            continue

        visibility = ";".join(
            "1" if p in remaining else "0"
            for _, remaining in frames
        )

        svg.append(
            f'<rect x="{x}" y="{y}" width="10" '
            f'height="10" rx="1.5" fill="{palette[level]}">'
            f'<animate attributeName="opacity" '
            f'values="{visibility}" '
            f'dur="{DURATION}s" calcMode="discrete" '
            f'repeatCount="indefinite"/>'
            f'</rect>'
        )

    # Growing snake
    max_length = max(len(s) for s, _ in frames)

    for i in range(max_length-1, -1, -1):
        xs, ys, opacity = [], [], []

        for snake, _ in frames:
            visible = i < len(snake)
            p = snake[i] if visible else snake[-1]
            x, y = position(p)

            xs.append(str(x))
            ys.append(str(y))
            opacity.append("1" if visible else "0")

        color = head if i == 0 else body

        svg.append(
            f'<rect x="{xs[0]}" y="{ys[0]}" '
            f'width="10" height="10" rx="2" '
            f'fill="{color}" opacity="{opacity[0]}">'
        )

        for attr, values in [
            ("x", xs), ("y", ys), ("opacity", opacity)
        ]:
            joined = ";".join(values)
            svg.append(
                f'<animate attributeName="{attr}" '
                f'values="{joined}" dur="{DURATION}s" '
                f'calcMode="discrete" '
                f'repeatCount="indefinite"/>'
            )

        svg.append("</rect>")

    svg.append("</svg>")

    Path("dist").mkdir(exist_ok=True)

    Path(f"dist/contribution-{theme}.svg").write_text(
        "\n".join(svg),
        encoding="utf-8"
    )

render("light")
render("dark")

print("Total contributions:", calendar["totalContributions"])
print("Active days:", len(foods))
print("Animation frames:", len(frames))
print("SVG files generated successfully.")
