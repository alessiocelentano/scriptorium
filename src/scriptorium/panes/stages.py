"""One-line pipeline progress in the header or a custom layout."""

from ..pane_api import Pane, PaneHost, PaneRect
from ..state import STAGE_ORDER, Stage


class StagesPane(Pane):
    name = "stages"
    borderless = True
    header = True

    def title(self, host: PaneHost) -> str:
        return "Progress"

    def rows(self, host: PaneHost) -> tuple[list[tuple[str, str]], int]:
        return [(self.chain(host, 200), "normal")], -1

    def chain(self, host: PaneHost, width: int) -> str:
        marks = {"done": "✓", "running": "▶", "failed": "!", "skipped": "–"}
        group = (host.group_position + " ") if host.group_position else ""
        stages = [
            s
            for s in STAGE_ORDER
            if (s != Stage.TIDY or host.config.tidy_notes == "review")
            and (s != Stage.FACT_CHECK or host.config.fact_check != "off")
        ]
        for size in (12, 5, 3, 1, 0):
            parts = [
                marks.get(host.stage_status.get(s.value, ""), "·") + s.value[:size] for s in stages
            ]
            line = group + (" " if size else "").join(parts)
            if len(line) <= width:
                return line
        return line[:width]

    def draw(self, host: PaneHost, rect: PaneRect) -> None:
        host.painter.addstr(rect.y, rect.x, self.chain(host, rect.w))
