"""Example 3-D mission route planning over a conservative voxel map."""

import math

from hud.simulation.navigation_3d import VoxelGrid, astar_3d, smooth_path_3d


def plan_demo_mission(cell_size_m=0.5):
    """Plan around a full-height wall with one narrow corridor.

    Returns (voxel_path, ENU_waypoints). The initial takeoff point is omitted
    from the waypoint list because the flight controller handles takeoff.
    """
    if not math.isfinite(cell_size_m) or cell_size_m <= 0:
        raise ValueError("cell size must be positive and finite")
    blocked = {(4, y, z) for y in range(8) if y != 4 for z in range(6)}
    grid = VoxelGrid(10, 8, 6, blocked)
    raw = astar_3d(grid, (0, 0, 4), (8, 6, 4))
    if not raw:
        raise RuntimeError("demo mission goal is unreachable")
    path = smooth_path_3d(grid, raw)
    waypoints = [tuple(float(v) * cell_size_m for v in cell) for cell in path[1:]]
    return path, waypoints
