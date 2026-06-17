# Task 1-3 algorithm plan

This plan follows the PDF workflow and the existing repositories:

- `pros_app`: rosbridge, SLAM, localization, Nav2
- `ros2_yolo_integration`: YOLO detection and `/yolo/target_info`
- `pros_car`: vehicle/arm control and auto navigation modes
- Unity must run in Windows, while ROS/Docker programs run in WSL/Linux.

## Required launch order

Use `run_unity_final_flow.bat`.

1. Start `rosbridge_server.sh`.
2. Open Unity in Windows.
3. In Unity, choose the required scoring scene, usually `FINAL PROJECT`.
4. Set `Car Mode` to `AI ROS2`.
5. For arm/door tasks, set `Arm Mode` to `AI ROS2`.
6. For mapping, start `slam_unity.sh`.
7. For scoring/navigation, start `localization_unity.sh`.
8. Start YOLO and run `ros2 run yolo_example_pkg yolo_node`.
9. Start pros_car and run `ros2 run pros_car_py robot_control`.

## Task 1: Locate & Observe, then Recovery

Recommended algorithm: waypoint finite-state machine + Nav2 global planner.

Use this because Task 1 is mostly point-to-point navigation on a known map. Nav2 already gives a planned path, and the existing `pros_car` code can follow the path by selecting the next global-plan point and correcting heading error.

States:

1. `GO_OBSERVE`: publish or select the observe waypoint near the bear.
2. `OBSERVE_WAIT`: when distance to goal is below the threshold, publish `STOP` for at least 5 seconds.
and get the bear (use URDF/TF + arm IK )back to intialpose(publish by foxglove).
3. `GO_HOME`: navigate to intialpose (lay down bear) .
4. `DONE`: stop.

Existing implementation hooks:

- Manual goal test: `robot_control` -> `Auto Navigation` -> `manual_auto_nav`, then publish `/goal_pose` from Foxglove.
- Autonomous waypoint test: edit `target_list` in `pros_car-main/pros_car-main/src/pros_car_py/pros_car_py/car_controller.py`, then use `target_auto_nav`.
- Path following logic: `pros_car-main/pros_car-main/src/pros_car_py/pros_car_py/nav_processing.py`.

## Task 2: Ascent, Descent, Recovery

Recommended algorithm: waypoint finite-state machine + Nav2 for approach/recovery + local bridge alignment controller.

Use Nav2 to reach bridge entry and return home. On the ramp/bridge itself, use a local controller because the bridge can be narrow and the 2D global map may not represent height/slope well.

States:

1. `GO_BRIDGE_ENTRY`: Nav2 waypoint to the bottom of the bridge.
2. `ALIGN_RAMP`: slow rotation/forward correction using lidar or depth values.
3. `ASCEND`: drive forward slowly while keeping bridge centerline.
4. `TOP_OBSERVE_OR_PICK`: stop or perform bear retrieval if required.
5. `DESCEND`: continue along the exit waypoint.
6. `GO_HOME`: Nav2 waypoint back to start.
7. `DONE`: stop.

Existing implementation hooks:

- Put bridge entry/top/exit/home waypoints into `target_list`.
- Use `target_auto_nav` for fixed waypoint sequence.
- For the ramp section, extend `custom_nav` or add a task-specific mode in `nav_processing.py`.
- For fixed testing, PDF suggests using `Racing2026` first because the bridge does not move. In `FinalProject`, the bridge may be randomized, so waypoint tuning must be rechecked.

## Task 3: Locate & Observe, Unlock, Clear

Recommended algorithm: Nav2 pre-positioning + YOLO visual servoing + URDF/TF arm IK or scripted arm sequence.

Use Nav2 to get close to the door area, then switch to visual servoing for final alignment. This matches the PDF suggestion that visual servoing is direct and accurate near the target, while Nav2 is better for global movement.

States:

1. `GO_DOOR_PREPOSE`: Nav2 waypoint in front of the door/bear.
2. `VISUAL_ALIGN`: use YOLO target center offset to rotate until centered.
3. `OBSERVE_WAIT`: stop for at least 5 seconds if required.
4. `UNLOCK`: use arm mode/IK or a fixed joint sequence to interact with the handle/lock(press down knob and push forward).
5. `CLEAR`: drive or push until the door is fully open.
6. `DONE`: stop.

Existing implementation hooks:

- YOLO output:
  - `/yolo/target_info[0]`: found flag
  - `/yolo/target_info[1]`: distance in meters
  - `/yolo/target_info[2]`: image-center pixel offset
- YOLO node file: `ros2_yolo_integration-main/ros2_yolo_integration-main/src/yolo_example_pkg/yolo_example_pkg/object_detect.py`
- Existing visual servoing logic: `camera_nav()` / `camera_nav_unity()` in `pros_car-main/pros_car-main/src/pros_car_py/pros_car_py/nav_processing.py`
- Existing menu mode: `robot_control` -> `Auto Navigation` -> `custom_nav`
- Arm control: `robot_control` -> `Automatic Arm Mode` -> `auto_arm_human`, or use manual arm control for tuning.

## Practical recommendation

Start with Task 1 and Task 2 using fixed Foxglove waypoints and `manual_auto_nav`. After the coordinates are reliable, move them into `target_list` and use `target_auto_nav`.

For Task 3, do not rely on map coordinates for the final 1-2 meters. Use Nav2 only to reach the door pre-pose, then switch to YOLO visual servoing because the PDF specifically notes that visual servoing is more accurate near the target and is less affected by SLAM drift.
