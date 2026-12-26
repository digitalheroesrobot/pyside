"""Educational 3-D path-planning algorithms for the AEROS AI laboratory."""

from heapq import heappop, heappush
import math
import random
import time

from hud.simulation.navigation_3d import VoxelGrid, line_is_free_3d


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


def rrt_star_3d(
    grid,
    start,
    goal,
    iterations=1800,
    step_size=3.0,
    neighbor_radius=5.0,
    goal_bias=0.12,
    seed=23,
):
    """RRT* with bounded iterations, collision-checked edges and safe rewiring."""
    start, goal = tuple(start), tuple(goal)
    if not grid.is_free(start) or not grid.is_free(goal):
        raise ValueError("start and goal must be free voxels")
    if iterations <= 0 or step_size <= 0 or neighbor_radius <= 0:
        raise ValueError("RRT* limits must be positive")
    rng = random.Random(seed)
    nodes = [start]
    parents = [-1]
    costs = [0.0]
    children = [set()]
    goal_parent = None
    goal_cost = math.inf

    for _ in range(iterations):
        sample = (
            goal
            if rng.random() < goal_bias
            else (
                rng.randrange(grid.width),
                rng.randrange(grid.height),
                rng.randrange(grid.depth),
            )
        )
        nearest_index = min(
            range(len(nodes)),
            key=lambda i: math.dist(nodes[i], sample),
        )
        nearest = nodes[nearest_index]
        span = math.dist(nearest, sample)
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
            i
            for i, point in enumerate(nodes)
            if math.dist(point, candidate) <= neighbor_radius
            and line_is_free_3d(grid, point, candidate)
        ]
        best_parent = nearest_index
        best_cost = costs[nearest_index] + math.dist(nearest, candidate)
        for index in near:
            proposed = costs[index] + math.dist(nodes[index], candidate)
            if proposed < best_cost:
                best_parent, best_cost = index, proposed

        new_index = len(nodes)
        nodes.append(candidate)
        parents.append(best_parent)
        costs.append(best_cost)
        children.append(set())
        children[best_parent].add(new_index)

        for index in near:
            if index == best_parent:
                continue
            ancestor = best_parent
            creates_cycle = False
            while ancestor >= 0:
                if ancestor == index:
                    creates_cycle = True
                    break
                ancestor = parents[ancestor]
            if creates_cycle:
                continue
            rewired_cost = best_cost + math.dist(candidate, nodes[index])
            if rewired_cost + 1e-9 >= costs[index]:
                continue
            previous_parent = parents[index]
            if previous_parent >= 0:
                children[previous_parent].discard(index)
            parents[index] = new_index
            children[new_index].add(index)
            delta = rewired_cost - costs[index]
            costs[index] = rewired_cost
            stack = list(children[index])
            while stack:
                descendant = stack.pop()
                costs[descendant] += delta
                stack.extend(children[descendant])

        if math.dist(candidate, goal) <= step_size and line_is_free_3d(
            grid, candidate, goal
        ):
            candidate_cost = best_cost + math.dist(candidate, goal)
            if candidate_cost < goal_cost:
                goal_parent, goal_cost = new_index, candidate_cost

    if goal_parent is None:
        return [], len(nodes)
    path = []
    index = goal_parent
    while index >= 0:
        path.append(nodes[index])
        index = parents[index]
    path.reverse()
    path.append(goal)
    return path, len(nodes)


def potential_field_3d(
    grid, start, goal, max_steps=2500, influence_radius=4.5, repulsion_gain=2.2
):
    """Greedy discrete artificial-potential-field planner.

    It is intentionally a local planner: local minima are reported as failure
    rather than silently substituting a different algorithm.
    """
    current, goal = tuple(start), tuple(goal)
    if not grid.is_free(current) or not grid.is_free(goal):
        raise ValueError("start and goal must be free voxels")
    radius = int(math.ceil(influence_radius))
    offsets = [
        (dx, dy, dz)
        for dx in range(-radius, radius + 1)
        for dy in range(-radius, radius + 1)
        for dz in range(-radius, radius + 1)
        if 0.0 < math.sqrt(dx * dx + dy * dy + dz * dz) < influence_radius
    ]
    field = {}
    for x in range(grid.width):
        for y in range(grid.height):
            for z in range(grid.depth):
                cell = (x, y, z)
                if not grid.is_free(cell):
                    continue
                repulsion = 0.0
                for dx, dy, dz in offsets:
                    obstacle = (x + dx, y + dy, z + dz)
                    if obstacle in grid.blocked:
                        distance = math.sqrt(dx * dx + dy * dy + dz * dz)
                        repulsion += (
                            repulsion_gain
                            * (1.0 / distance - 1.0 / influence_radius) ** 2
                        )
                field[cell] = repulsion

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
            score = math.dist(neighbor, goal) + field.get(neighbor, 0.0)
            candidates.append((score, math.dist(neighbor, goal), neighbor))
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
        valid = all(line_is_free_3d(grid, a, b) for a, b in zip(path, path[1:]))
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
