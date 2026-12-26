"""Educational 3-D path-planning algorithms for the AEROS AI laboratory."""

from heapq import heappop, heappush
import math
import random
import time

from hud.simulation.navigation_3d import VoxelGrid, astar_3d, line_is_free_3d


def path_length_3d(path):
    return sum(math.dist(a, b) for a, b in zip(path, path[1:]))


def _astar_with_count(grid, start, goal):
    start, goal = tuple(start), tuple(goal)
    frontier = [(math.dist(start, goal), 0.0, start)]
    parents = {start: None}
    costs = {start: 0.0}
    expanded = 0
    while frontier:
        _, cost, current = heappop(frontier)
        if cost > costs[current]:
            continue
        expanded += 1
        if current == goal:
            path = []
            node = current
            while node is not None:
                path.append(node)
                node = parents[node]
            return list(reversed(path)), expanded
        for neighbor, step_cost in grid.neighbors(current):
            new_cost = cost + step_cost
            if new_cost < costs.get(neighbor, math.inf):
                costs[neighbor] = new_cost
                parents[neighbor] = current
                heappush(
                    frontier,
                    (new_cost + math.dist(neighbor, goal), new_cost, neighbor),
                )
    return [], expanded


def rrt_star_3d(grid, start, goal, iterations=1800, step_size=3.0,
                neighbor_radius=5.0, goal_bias=0.12, seed=23):
    """RRT* with bounded iterations, collision-checked edges and tree rewiring."""
    start, goal = tuple(start), tuple(goal)
    if not grid.is_free(start) or not grid.is_free(goal):
        raise ValueError("start and goal must be free voxels")
    if iterations <= 0 or step_size <= 0 or neighbor_radius <= 0:
        raise ValueError("RRT* limits must be positive")
    rng = random.Random(seed)
    nodes = [start]
    parents = [-1]
    costs = [0.0]
    goal_index = None

    def distance(a, b):
        return math.dist(a, b)

    for _ in range(iterations):
        sample = goal if rng.random() < goal_bias else (
            rng.randrange(grid.width), rng.randrange(grid.height),
            rng.randrange(grid.depth),
        )
        nearest_index = min(range(len(nodes)), key=lambda i: distance(nodes[i], sample))
        nearest = nodes[nearest_index]
        span = distance(nearest, sample)
        if span <= 1e-9:
            continue
        scale = min(1.0, step_size / span)
        candidate = tuple(
            int(round(nearest[axis] + (sample[axis] - nearest[axis]) * scale))
            for axis in range(3)
        )
        if candidate == nearest or not grid.is_free(candidate):
            continue
        if not line_is_free_3d(grid, nearest, candidate):
            continue

        near = [
            i for i, point in enumerate(nodes)
            if distance(point, candidate) <= neighbor_radius
            and line_is_free_3d(grid, point, candidate)
        ]
        best_parent = nearest_index
        best_cost = costs[nearest_index] + distance(nearest, candidate)
        for index in near:
            proposed = costs[index] + distance(nodes[index], candidate)
            if proposed < best_cost:
                best_parent, best_cost = index, proposed

        new_index = len(nodes)
        nodes.append(candidate)
        parents.append(best_parent)
        costs.append(best_cost)

        for index in near:
            if index == best_parent or index == 0:
                continue
            rewired_cost = best_cost + distance(candidate, nodes[index])
            if rewired_cost + 1e-9 < costs[index]:
                old_parent = parents[index]
                if old_parent >= 0:
                    parents[index] = new_index
                    delta = rewired_cost - costs[index]
                    costs[index] = rewired_cost
                    stack = [index]
                    while stack:
                        current = stack.pop()
                        for child, parent in enumerate(parents):
                            if parent == current:
                                costs[child] += delta
                                stack.append(child)

        if distance(candidate, goal) <= step_size and line_is_free_3d(
            grid, candidate, goal
        ):
            candidate_cost = best_cost + distance(candidate, goal)
            if goal_index is None:
                goal_index = len(nodes)
                nodes.append(goal)
                parents.append(new_index)
                costs.append(candidate_cost)
            elif candidate_cost < costs[goal_index]:
                parents[goal_index] = new_index
                costs[goal_index] = candidate_cost

    if goal_index is None:
        return [], len(nodes)
    path = []
    index = goal_index
    while index >= 0:
        path.append(nodes[index])
        index = parents[index]
    path.reverse()
    return path, len(nodes)


def potential_field_3d(grid, start, goal, max_steps=2500,
                       influence_radius=4.5, repulsion_gain=2.2):
    """Greedy discrete artificial-potential-field planner.

    It is intentionally a local planner: local minima are reported as failure
    rather than silently substituting a different algorithm.
    """
    current, goal = tuple(start), tuple(goal)
    if not grid.is_free(current) or not grid.is_free(goal):
        raise ValueError("start and goal must be free voxels")
    visited = {current}
    path = [current]
    expanded = 0
    for _ in range(max_steps):
        if current == goal:
            return path, expanded
        candidates = []
        for neighbor, _ in grid.neighbors(current):
            expanded += 1
            if neighbor in visited:
                continue
            goal_distance = math.dist(neighbor, goal)
            repulsion = 0.0
            for obstacle in grid.blocked:
                distance = math.dist(neighbor, obstacle)
                if distance < influence_radius:
                    repulsion += repulsion_gain * (
                        1.0 / max(distance, 0.5) - 1.0 / influence_radius
                    ) ** 2
            score = goal_distance + repulsion
            candidates.append((score, goal_distance, neighbor))
        if not candidates:
            break
        candidates.sort()
        next_cell = candidates[0][2]
        if math.dist(next_cell, goal) >= math.dist(current, goal) and (
            candidates[0][0] >= math.dist(current, goal) + 0.15
        ):
            break
        current = next_cell
        visited.add(current)
        path.append(current)
    return (path if current == goal else []), expanded


def plan_path_3d(grid, start, goal, algorithm="A*", seed=23):
    """Run one planner and return comparable metrics and a collision-safe path."""
    planners = {
        "A*": lambda: _astar_with_count(grid, start, goal),
        "RRT*": lambda: rrt_star_3d(grid, start, goal, seed=seed),
        "POTENTIAL FIELD": lambda: potential_field_3d(grid, start, goal),
    }
    if algorithm not in planners:
        raise ValueError("unsupported path-planning algorithm")
    started = time.perf_counter()
    path, expanded = planners[algorithm]()
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    valid = bool(path) and path[0] == tuple(start) and path[-1] == tuple(goal)
    if valid:
        valid = all(
            line_is_free_3d(grid, a, b)
            for a, b in zip(path, path[1:])
        )
    return {
        "algorithm": algorithm,
        "path": path if valid else [],
        "success": valid,
        "expanded": expanded,
        "path_length": path_length_3d(path) if valid else 0.0,
        "elapsed_ms": elapsed_ms,
        "waypoints": len(path) if valid else 0,
    }


def create_demo_obstacle_field():
    """Create a repeatable 3-D corridor with two offset obstacle barriers."""
    blocked = set()
    width, height, depth = 32, 22, 8
    for x in range(10, 14):
        for y in range(0, 17):
            if not 7 <= y <= 9:
                for z in range(depth):
                    blocked.add((x, y, z))
    for x in range(20, 24):
        for y in range(5, height):
            if not 13 <= y <= 15:
                for z in range(depth):
                    blocked.add((x, y, z))
    return VoxelGrid(width, height, depth, blocked), (2, 3, 2), (29, 18, 5)
