"""3-D voxel A* path planning for educational UAV navigation.

Cells are integer (x, y, z) voxels. A path is geometric only: it does not
model vehicle dynamics, wind, stopping distance, or continuous-time collision.
"""

from heapq import heappop, heappush
from itertools import product
import math


def _build_neighbor_steps():
    """Precompute 26 moves, Euclidean costs and conservative corner checks."""
    steps = []
    for delta in product((-1, 0, 1), repeat=3):
        if delta == (0, 0, 0):
            continue
        axes = tuple(index for index, value in enumerate(delta) if value)
        checks = []
        for mask in range(1, 1 << len(axes)):
            offset = [0, 0, 0]
            for bit, axis in enumerate(axes):
                if mask & (1 << bit):
                    offset[axis] = delta[axis]
            checks.append(tuple(offset))
        cost = math.sqrt(sum(value * value for value in delta))
        steps.append((delta, cost, tuple(checks)))
    return tuple(steps)


_NEIGHBOR_STEPS = _build_neighbor_steps()


class VoxelGrid:
    """Finite 3-D occupancy grid with conservative diagonal transitions."""

    def __init__(self, width, height, depth, blocked=()):
        dimensions = (width, height, depth)
        if any(
            not isinstance(v, int) or isinstance(v, bool) or v <= 0 for v in dimensions
        ):
            raise ValueError("voxel dimensions must be positive integers")
        self.width, self.height, self.depth = dimensions
        self.blocked = {tuple(cell) for cell in blocked}
        if any(len(cell) != 3 or not self.in_bounds(cell) for cell in self.blocked):
            raise ValueError("blocked voxels must be 3-D cells inside the grid")

    def in_bounds(self, cell):
        return (
            len(cell) == 3
            and 0 <= cell[0] < self.width
            and 0 <= cell[1] < self.height
            and 0 <= cell[2] < self.depth
        )

    def is_free(self, cell):
        return self.in_bounds(cell) and tuple(cell) not in self.blocked

    @staticmethod
    def _transition_is_free(current, delta, is_free):
        """Require every intermediate face/edge voxel for a diagonal step."""
        axes = [i for i, value in enumerate(delta) if value]
        for mask in range(1, 1 << len(axes)):
            probe = list(current)
            for bit, axis in enumerate(axes):
                if mask & (1 << bit):
                    probe[axis] += delta[axis]
            if not is_free(tuple(probe)):
                return False
        return True

    def neighbors(self, cell):
        """Yield collision-safe neighbors without per-expansion setup work."""
        for delta, cost, checks in _NEIGHBOR_STEPS:
            if all(
                self.is_free(tuple(cell[i] + offset[i] for i in range(3)))
                for offset in checks
            ):
                neighbor = tuple(cell[i] + delta[i] for i in range(3))
                yield neighbor, cost


def astar_3d(grid, start, goal):
    """Return a minimum-cost 26-connected voxel path, including endpoints."""
    start, goal = tuple(start), tuple(goal)
    if not grid.is_free(start) or not grid.is_free(goal):
        raise ValueError("start and goal must be free voxels")
    frontier = [(0.0, 0.0, start)]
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
                heuristic = math.dist(nxt, goal)
                heappush(frontier, (new_cost + heuristic, new_cost, nxt))
    return []


def line_is_free_3d(grid, start, end):
    """Conservatively voxel-traverse a segment, rejecting diagonal corner cuts."""
    current = tuple(start)
    end = tuple(end)
    if not grid.is_free(current) or not grid.is_free(end):
        return False
    delta = tuple(end[i] - current[i] for i in range(3))
    steps = max(abs(v) for v in delta)
    if steps == 0:
        return True
    previous = current
    for step in range(1, steps + 1):
        point = tuple(round(current[i] + delta[i] * step / steps) for i in range(3))
        move = tuple(point[i] - previous[i] for i in range(3))
        if any(abs(v) > 1 for v in move):
            return False
        if not grid._transition_is_free(previous, move, grid.is_free):
            return False
        previous = point
    return True


def smooth_path_3d(grid, path):
    """Greedily shortcut a voxel path without crossing occupied voxels."""
    path = [tuple(point) for point in path]
    if any(not grid.is_free(point) for point in path):
        raise ValueError("path must contain only free voxels")
    if len(path) <= 2:
        return path
    result = [path[0]]
    anchor = 0
    while anchor < len(path) - 1:
        candidate = len(path) - 1
        while candidate > anchor + 1 and not line_is_free_3d(
            grid, path[anchor], path[candidate]
        ):
            candidate -= 1
        result.append(path[candidate])
        anchor = candidate
    return result
