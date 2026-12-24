"""Grid-based A* navigation primitives for drone path-planning lessons.

Coordinates are integer (x, y) grid cells. Occupancy is a set of blocked cells;
this is a 2-D teaching planner, not a 3-D or dynamically feasible trajectory.
"""

from heapq import heappop, heappush
import math


class OccupancyGrid:
    def __init__(self, width, height, blocked=()):
        if (
            not isinstance(width, int)
            or not isinstance(height, int)
            or width <= 0
            or height <= 0
        ):
            raise ValueError("grid dimensions must be positive integers")
        self.width = width
        self.height = height
        self.blocked = {tuple(cell) for cell in blocked}
        if any(not self.in_bounds(cell) for cell in self.blocked):
            raise ValueError("blocked cells must be inside the grid")

    def in_bounds(self, cell):
        x, y = cell
        return 0 <= x < self.width and 0 <= y < self.height

    def is_free(self, cell):
        return self.in_bounds(cell) and tuple(cell) not in self.blocked

    def neighbors(self, cell):
        x, y = cell
        for dx, dy in (
            (1, 0),
            (-1, 0),
            (0, 1),
            (0, -1),
            (1, 1),
            (1, -1),
            (-1, 1),
            (-1, -1),
        ):
            nxt = (x + dx, y + dy)
            if not self.is_free(nxt):
                continue
            # Prevent diagonal motion through the corner of two obstacles.
            if (
                dx
                and dy
                and (not self.is_free((x + dx, y)) or not self.is_free((x, y + dy)))
            ):
                continue
            yield nxt, math.sqrt(2.0) if dx and dy else 1.0


def astar(grid, start, goal):
    """Return the lowest-cost 8-connected path, including start and goal."""
    start, goal = tuple(start), tuple(goal)
    if not grid.is_free(start) or not grid.is_free(goal):
        raise ValueError("start and goal must be free cells")
    frontier = []
    heappush(frontier, (0.0, 0.0, start))
    came_from = {start: None}
    cost_so_far = {start: 0.0}
    while frontier:
        _, cost, current = heappop(frontier)
        if cost > cost_so_far[current]:
            continue
        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = came_from[current]
            return list(reversed(path))
        for nxt, step_cost in grid.neighbors(current):
            new_cost = cost + step_cost
            if new_cost < cost_so_far.get(nxt, math.inf):
                cost_so_far[nxt] = new_cost
                came_from[nxt] = current
                dx, dy = goal[0] - nxt[0], goal[1] - nxt[1]
                heuristic = math.hypot(dx, dy)
                heappush(frontier, (new_cost + heuristic, new_cost, nxt))
    return []


def line_is_free(grid, start, end):
    """Check a grid-cell segment with integer Bresenham traversal."""
    x0, y0 = start
    x1, y1 = end
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    while True:
        if not grid.is_free((x0, y0)):
            return False
        if (x0, y0) == (x1, y1):
            return True
        e2 = 2 * err
        move_x = e2 > -dy
        move_y = e2 < dx
        if move_x and move_y:
            if not grid.is_free((x0 + sx, y0)) or not grid.is_free((x0, y0 + sy)):
                return False
        if move_x:
            err -= dy
            x0 += sx
        if move_y:
            err += dx
            y0 += sy


def smooth_path(grid, path):
    """Greedily remove intermediate cells while preserving obstacle clearance."""
    path = [tuple(point) for point in path]
    if len(path) <= 2:
        return path
    result = [path[0]]
    anchor = 0
    while anchor < len(path) - 1:
        candidate = len(path) - 1
        while candidate > anchor + 1 and not line_is_free(
            grid, path[anchor], path[candidate]
        ):
            candidate -= 1
        result.append(path[candidate])
        anchor = candidate
    return result
