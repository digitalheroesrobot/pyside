# Drone Engineering: First-Principles Curriculum

This curriculum is a structured engineering course, not a claim that the HUD is a
certified autopilot. Each lesson requires derivation, implementation, tests, and
an explanation of model limitations. The reference implementation uses Python
and the repository's educational simulator. ROS 2, PySide6, Open3D, NumPy, and
PyQtGraph may be used as supporting tools; core algorithms are implemented from
first principles before comparing them with library implementations.

## Learning outcomes

By the end, a learner should be able to derive a multirotor model, transform
vectors between frames, interpret IMU/GNSS/barometer/magnetometer data, implement
and test estimators and feedback controllers, plan collision-free 3-D routes,
execute waypoint missions in simulation, design telemetry and command protocols,
and construct a defensible verification and safety case.

## Course sequence

### Part I — Mathematics and physical foundations

1. **Engineering mathematics** — vectors, matrices, dot/cross products, norms,
   derivatives, integrals, numerical integration, units, dimensional analysis.
   Lab: implement vector algebra and verify identities with property tests.
2. **Coordinate frames** — ENU/NED world frames, body and sensor frames, frame
   graphs, homogeneous transforms, rotation matrices, transform composition and
   inverse. Lab: transform a surveyed point from world to body and back.
3. **Attitude representations** — roll/pitch/yaw, intrinsic/extrinsic order,
   quaternion geometry, normalization, multiplication, conjugation, SLERP and
   singularities. Lab: compare matrix and quaternion rotations.
4. **Rigid-body mechanics** — Newton-Euler equations, mass, inertia tensor,
   angular momentum, gyroscopic coupling, gravity and drag. Lab: derive and
   integrate a free rigid body.
5. **Aerodynamics** — lift/drag, angle of attack, induced velocity, rotor inflow,
   ground effect, blade-element concepts, Reynolds number and density effects.
   Lab: compare the quadratic rotor thrust approximation with measured data.
6. **Propulsion and powertrain** — propeller geometry, motor KV, torque constant,
   ESC commutation/PWM, motor time constants, thrust/torque curves, thermal and
   current limits. Lab: identify a first-order motor model from step response.

### Part II — Vehicle modelling and simulation

7. **Multirotor geometry** — Quad-X rotor locations, spin directions, control
   allocation matrix, collective thrust and roll/pitch/yaw torque signs.
8. **Six-degree-of-freedom dynamics** — body-to-world force rotation, translation,
   angular dynamics and Euler-rate mapping. Lab: implement a fixed-step model.
9. **Numerical simulation** — explicit/ semi-implicit Euler, RK4, integration
   error, sample rate, solver stability and deterministic replay.
10. **Actuator and environment models** — motor lag, saturation, battery sag,
    wind, turbulence, drag, ground contact and sensor vibration.
11. **Model identification** — estimate mass, inertia, thrust coefficient, drag
    and motor time constant from repeatable experiments. Quantify uncertainty.
12. **Simulation validation** — conservation checks, hover equilibrium,
    step-response comparison, convergence under timestep refinement, regression
    tests and scenario coverage.

### Part III — Sensors and state estimation

13. **IMU fundamentals** — MEMS gyroscopes and accelerometers, specific force,
    bias, scale factor, noise density, random walk, vibration and aliasing.
14. **Magnetometer and compass** — hard/soft-iron effects, tilt compensation,
    declination, magnetic disturbances and heading observability.
15. **GNSS and barometry** — position/velocity uncertainty, update rates,
    multipath, latency, pressure altitude, temperature and datum differences.
16. **Attitude estimation** — gyro integration, accelerometer gravity correction,
    complementary filters, magnetic yaw correction and innovation gating.
17. **Kalman filtering** — state-space models, covariance propagation, Jacobians,
    process/measurement noise, EKF update, residuals and observability.
18. **Navigation estimation** — error-state formulation, inertial/GNSS fusion,
    lever arms, time synchronization, delayed measurements and fault detection.
    Lab: compare truth, raw sensors and estimated state over repeatable runs.

### Part IV — Control and guidance

19. **Control foundations** — open/closed loop, stability, poles, bandwidth,
    overshoot, damping, steady-state error and actuator constraints.
20. **Rate and attitude control** — cascaded PID, feed-forward, anti-windup,
    derivative filtering, setpoint shaping and saturation recovery.
21. **Altitude and position control** — thrust linearization, hover compensation,
    ENU acceleration requests, heading-aligned body commands and gain tuning.
22. **Guidance and trajectory generation** — waypoint acceptance, look-ahead,
    velocity/acceleration limits, jerk-limited profiles and stopping distance.
23. **Mission state machines** — pre-arm checks, takeoff, mission, hold, RTL,
    landing, abort, pause/resume and explicit transition guards.
24. **Fault handling** — lost GNSS, degraded IMU, low battery, motor failure,
    geofence breach, communication loss and safe-state selection.

### Part V — Navigation, mapping and autonomy

25. **Occupancy mapping** — grids, voxels, coordinate indexing, obstacle inflation,
    sensor uncertainty and map resolution.
26. **Search algorithms** — Dijkstra, A*, admissible heuristics, 2-D/3-D
    connectivity, diagonal corner-cutting and path smoothing.
27. **Dynamic feasibility** — minimum turning radius, climb/descent limits,
    acceleration, jerk, wind and time-parameterized trajectories. A geometric
    path alone is not a flyable trajectory.
28. **Perception and 3-D geometry** — camera models, depth, point clouds,
    Open3D registration, voxelization, ground/obstacle segmentation and uncertainty.
29. **Multi-agent operations** — coordinate assignment, deconfliction, separation
    constraints, shared maps, clock synchronization and fleet health monitoring.

### Part VI — Systems engineering and verification

30. **Embedded architecture** — real-time scheduling, control-loop deadlines,
    watchdogs, process isolation, CPU/GPU responsibilities and deterministic logs.
31. **Communications** — telemetry vs command channels, framing, checksums,
    sequence numbers, acknowledgements, retries, latency, link budgets and security.
32. **Ground-control station** — PySide6 page architecture, event-driven UI,
    telemetry plotting, map layers, operator alerts, command confirmation and logs.
33. **Energy and endurance** — battery chemistry, voltage/current/power, internal
    resistance, state of charge, thermal limits, reserve policy and landing margin.
34. **Airspace and operational safety** — risk assessment, operational limits,
    geofencing, lost-link procedures, human supervision and regulatory research.
35. **Verification and validation** — unit, property, integration, software-in-loop,
    hardware-in-loop, fault injection, flight-test cards and traceability.
36. **Capstone review** — demonstrate a complete simulated mission, publish
    assumptions and test evidence, explain failures, and defend a safety case.

## Integrated practical projects

1. **Quadrotor from equations** — derive the mixer and rigid-body equations,
   implement the simulator, and verify hover and torque signs.
2. **Sensor laboratory** — generate repeatable IMU/GNSS/barometer/magnetometer
   data, estimate noise and bias, and compare sensor readings with truth.
3. **Attitude and navigation estimator** — implement a complementary filter,
   then an EKF as a separate project; compare error and covariance consistency.
4. **Autopilot control loops** — tune rate, attitude, altitude and position loops
   using step responses and documented stability/performance metrics.
5. **3-D mission planner** — create a voxel map, inflate obstacles, plan with A*,
   smooth collision-free segments, and time-parameterize a feasible route.
6. **Mission and failsafe manager** — execute waypoints with guarded transitions,
   RTL, geofence and injected GNSS/link/battery faults.
7. **Ground-control station** — show truth vs estimate, planned vs flown path,
   battery reserve, link quality, active failsafe and event log.
8. **Verification campaign** — run automated regressions and repeatable fault
   scenarios; produce requirements-to-test traceability and a risk report.

## Assessment standard

A project is not complete because the 3-D model moves. Every feature must include:
(1) stated assumptions and units, (2) a derivation or algorithm explanation,
(3) implementation, (4) tests including boundary/failure cases, (5) measured
performance/error, and (6) explicit limitations. Never describe this repository
as flight-ready or use it to command a real aircraft without a separate,
independently reviewed hardware integration and validation program.

## Exercise/reference map

The pure-Python reference functions and automated tests are in
`education/drone_engineering_exercises.py` and
`tests/test_drone_engineering_exercises.py`. They are deliberately small
building blocks; learners should derive each result before consulting the code.
