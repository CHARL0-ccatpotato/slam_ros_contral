import math
import time

from pros_car_py.nav2_utils import cal_distance
from pros_car_py.task_config import TASK_CONFIG


class TaskAutoController:
    """Finite-state controllers for final project Task 1-3."""

    TASK_MODES = {"task1", "task2", "task3", "all_tasks"}

    def __init__(self, ros_communicator, nav_processing):
        self.ros_communicator = ros_communicator
        self.nav_processing = nav_processing
        self.data_processor = nav_processing.data_processor
        self.mode = None
        self.task = None
        self.state = "IDLE"
        self.state_started_at = time.monotonic()
        self.home_xy = None
        self.done = False
        self.sequence = []
        self.sequence_index = 0
        self.arm_sequence = []
        self.arm_index = 0
        self.last_log = None

    def start(self, mode):
        if mode == self.mode and self.state != "IDLE":
            return

        self.mode = mode
        self.sequence = ["task1", "task2", "task3"] if mode == "all_tasks" else [mode]
        self.sequence_index = 0
        self.done = False
        self.home_xy = None
        self._start_task(self.sequence[self.sequence_index])

    def stop(self):
        self.mode = None
        self.task = None
        self.state = "IDLE"
        self.done = True
        self.nav_processing.reset_nav_process()
        self.ros_communicator.publish_car_control("STOP")

    def is_done(self):
        return self.done

    def step(self):
        if self.state == "IDLE" or self.done:
            return "STOP"

        if self.home_xy is None:
            self.home_xy = self._current_xy()
            if self.home_xy is None:
                self._log("Waiting for /amcl_pose before starting task.")
                return "STOP"
            self._log(f"Captured recovery point: {self.home_xy}")

        if self.task == "task1":
            action = self._step_task1()
        elif self.task == "task2":
            action = self._step_task2()
        elif self.task == "task3":
            action = self._step_task3()
        else:
            action = "STOP"

        if self.state == "DONE":
            self._advance_task_or_finish()
            return "STOP"
        return action

    def _start_task(self, task):
        self.task = task
        self.arm_sequence = []
        self.arm_index = 0
        self.nav_processing.reset_nav_process()

        if task == "task1":
            self._transition("TASK1_GO_OBSERVE")
        elif task == "task2":
            self._transition("TASK2_GO_BRIDGE_ENTRY")
        elif task == "task3":
            self._transition("TASK3_GO_DOOR_PREPOSE")
        else:
            self._transition("DONE")

    def _advance_task_or_finish(self):
        if self.sequence_index + 1 < len(self.sequence):
            self.sequence_index += 1
            self._start_task(self.sequence[self.sequence_index])
        else:
            self.done = True
            self.mode = None
            self._transition("IDLE")
            self.task = None
            self.ros_communicator.publish_car_control("STOP")
            self._log("All requested tasks finished.")

    def _step_task1(self):
        cfg = TASK_CONFIG["task1"]
        if self.state == "TASK1_GO_OBSERVE":
            return self._nav_to(cfg["observe_waypoint"], "TASK1_FIND_BEAR")
        if self.state == "TASK1_FIND_BEAR":
            return self._visual_servo_action(
                "TASK1_OBSERVE_WAIT", target_distance=cfg["bear_distance_m"]
            )
        if self.state == "TASK1_OBSERVE_WAIT":
            return self._wait_then("STOP", TASK_CONFIG["navigation"]["observe_seconds"], "TASK1_GO_HOME")
        if self.state == "TASK1_GO_HOME":
            return self._nav_to(self.home_xy, "DONE")
        return "STOP"

    def _step_task2(self):
        cfg = TASK_CONFIG["task2"]
        bridge_cfg = TASK_CONFIG["bridge"]

        if self.state == "TASK2_GO_BRIDGE_ENTRY":
            return self._nav_to(cfg["bridge_entry"], "TASK2_ALIGN_RAMP")
        if self.state == "TASK2_ALIGN_RAMP":
            return self._wait_then(self._bridge_align_action(), bridge_cfg["align_seconds"], "TASK2_ASCEND")
        if self.state == "TASK2_ASCEND":
            return self._wait_then(self._bridge_align_action(), bridge_cfg["ascend_seconds"], "TASK2_FIND_BEAR")
        if self.state == "TASK2_FIND_BEAR":
            return self._visual_servo_action(
                "TASK2_PICK_BEAR", target_distance=cfg["bear_distance_m"]
            )
        if self.state == "TASK2_PICK_BEAR":
            return self._run_arm_sequence(cfg.get("bridge_pick_sequence_deg", []), "TASK2_TOP_WAIT")
        if self.state == "TASK2_TOP_WAIT":
            return self._wait_then("STOP", bridge_cfg["top_wait_seconds"], "TASK2_DESCEND")
        if self.state == "TASK2_DESCEND":
            return self._wait_then(self._bridge_align_action(), bridge_cfg["descend_seconds"], "TASK2_GO_BRIDGE_EXIT")
        if self.state == "TASK2_GO_BRIDGE_EXIT":
            return self._nav_to(cfg["bridge_exit"], "TASK2_GO_HOME")
        if self.state == "TASK2_GO_HOME":
            return self._nav_to(self.home_xy, "DONE")
        return "STOP"

    def _step_task3(self):
        cfg = TASK_CONFIG["task3"]
        if self.state == "TASK3_GO_DOOR_PREPOSE":
            return self._nav_to(cfg["door_prepose"], "TASK3_VISUAL_ALIGN")
        if self.state == "TASK3_VISUAL_ALIGN":
            return self._visual_servo_action("TASK3_OBSERVE_WAIT")
        if self.state == "TASK3_OBSERVE_WAIT":
            return self._wait_then("STOP", TASK_CONFIG["navigation"]["observe_seconds"], "TASK3_UNLOCK")
        if self.state == "TASK3_UNLOCK":
            return self._run_arm_sequence(cfg.get("unlock_sequence_deg", []), "TASK3_CLEAR")
        if self.state == "TASK3_CLEAR":
            return self._wait_then("FORWARD_SLOW", cfg["clear_seconds"], "DONE")
        return "STOP"

    def _nav_to(self, goal, next_state):
        if goal is None:
            self._log("Missing waypoint. Check task_config.py.")
            return "STOP"

        action = self.nav_processing.get_action_from_nav2_plan_no_dynamic_p_2_p(
            goal_coordinates=goal
        )
        if self.nav_processing.get_finish_flag():
            self.nav_processing.reset_nav_process()
            self._transition(next_state)
            return "STOP"
        return self._safe_nav_action(action)

    def _wait_then(self, action, seconds, next_state):
        if self._state_elapsed() >= seconds:
            self._transition(next_state)
            return "STOP"
        return action

    def _run_arm_sequence(self, sequence, next_state):
        if not sequence:
            self._transition(next_state)
            return "STOP"

        if self.arm_sequence is not sequence:
            self.arm_sequence = sequence
            self.arm_index = 0
            self.state_started_at = time.monotonic()

        if self.arm_index >= len(self.arm_sequence):
            self.arm_sequence = []
            self._transition(next_state)
            return "STOP"

        step = self.arm_sequence[self.arm_index]
        positions = [math.radians(float(angle)) for angle in step["positions"]]
        self.ros_communicator.publish_robot_arm_angle(positions)

        if self._state_elapsed() >= float(step.get("duration", 0.8)):
            self.arm_index += 1
            self.state_started_at = time.monotonic()
        return "STOP"

    def _visual_servo_action(self, next_state, target_distance=None):
        cfg = TASK_CONFIG["visual_servo"]
        info = self.data_processor.get_yolo_target_info()
        if not info or len(info) < 3 or info[0] < 0.5:
            return cfg["lost_target_action"]

        distance = float(info[1])
        delta_x = float(info[2])
        stop_distance = cfg["target_distance_m"] if target_distance is None else target_distance

        if delta_x > cfg["pixel_tolerance"]:
            return "CLOCKWISE_ROTATION_SLOW"
        if delta_x < -cfg["pixel_tolerance"]:
            return "COUNTERCLOCKWISE_ROTATION_SLOW"
        if distance > stop_distance or distance <= 0.0:
            return "FORWARD_SLOW"

        self._transition(next_state)
        return "STOP"

    def _bridge_align_action(self):
        cfg = TASK_CONFIG["bridge"]
        depths = self.data_processor.get_camera_x_multi_depth()
        if not depths or len(depths) < 20:
            return self._bridge_lidar_align_action()

        left = self._valid_depths(depths[0:7])
        front = self._valid_depths(depths[7:13])
        right = self._valid_depths(depths[13:20])

        if front and min(front) < cfg["front_clearance_m"]:
            left_avg = self._avg(left) or 0.0
            right_avg = self._avg(right) or 0.0
            if left_avg > right_avg:
                return "COUNTERCLOCKWISE_ROTATION_SLOW"
            return "CLOCKWISE_ROTATION_SLOW"

        left_avg = self._avg(left)
        right_avg = self._avg(right)
        if left_avg is None or right_avg is None:
            return "FORWARD_SLOW"

        error = right_avg - left_avg
        if error > cfg["center_deadband_m"]:
            return "CLOCKWISE_ROTATION_SLOW"
        if error < -cfg["center_deadband_m"]:
            return "COUNTERCLOCKWISE_ROTATION_SLOW"
        return "FORWARD_SLOW"

    def _bridge_lidar_align_action(self):
        cfg = TASK_CONFIG["bridge"]
        try:
            lidar = self.data_processor.get_processed_lidar()
        except Exception:
            return "FORWARD_SLOW"
        if not lidar or len(lidar) < 20:
            return "FORWARD_SLOW"

        third = len(lidar) // 3
        front = self._valid_depths(lidar[:third])
        left = self._valid_depths(lidar[third : 2 * third])
        right = self._valid_depths(lidar[2 * third :])

        if front and min(front) < cfg["front_clearance_m"]:
            left_avg = self._avg(left) or 0.0
            right_avg = self._avg(right) or 0.0
            if left_avg > right_avg:
                return "COUNTERCLOCKWISE_ROTATION_SLOW"
            return "CLOCKWISE_ROTATION_SLOW"

        left_avg = self._avg(left)
        right_avg = self._avg(right)
        if left_avg is None or right_avg is None:
            return "FORWARD_SLOW"

        error = right_avg - left_avg
        if error > cfg["center_deadband_m"]:
            return "CLOCKWISE_ROTATION_SLOW"
        if error < -cfg["center_deadband_m"]:
            return "COUNTERCLOCKWISE_ROTATION_SLOW"
        return "FORWARD_SLOW"

    def _safe_nav_action(self, action):
        slow_actions = {
            "FORWARD": "FORWARD_SLOW",
            "CLOCKWISE_ROTATION": "CLOCKWISE_ROTATION_SLOW",
            "COUNTERCLOCKWISE_ROTATION": "COUNTERCLOCKWISE_ROTATION_SLOW",
        }
        action = slow_actions.get(action, action)
        if action in ("FORWARD", "FORWARD_SLOW") and self._front_obstacle_close():
            return "STOP"
        return action

    def _front_obstacle_close(self):
        cfg = TASK_CONFIG["nav_safety"]
        stop_distance = float(cfg["front_stop_m"])

        depths = self.data_processor.get_camera_x_multi_depth()
        if depths and len(depths) >= 13:
            front_depths = self._valid_depths(depths[7:13])
            if front_depths and min(front_depths) < stop_distance:
                self._log(
                    f"Front obstacle detected by depth: {min(front_depths):.2f}m"
                )
                return True

        try:
            lidar = self.data_processor.get_processed_lidar()
        except Exception:
            lidar = None
        if lidar and len(lidar) >= 20:
            front_count = max(1, len(lidar) // 3)
            front_lidar = self._valid_depths(lidar[:front_count])
            if front_lidar and min(front_lidar) < stop_distance:
                self._log(
                    f"Front obstacle detected by lidar: {min(front_lidar):.2f}m"
                )
                return True

        return False

    def _current_xy(self):
        try:
            pose = self.data_processor.get_processed_amcl_pose()
        except Exception:
            return None
        if not pose:
            return None
        position, _ = pose
        if not position:
            return None
        return [float(position[0]), float(position[1])]

    def _transition(self, state):
        self.state = state
        self.state_started_at = time.monotonic()
        self.arm_sequence = []
        self.arm_index = 0
        self._log(f"{self.task}: {state}")

    def _state_elapsed(self):
        return time.monotonic() - self.state_started_at

    def _valid_depths(self, values):
        valid = []
        for value in values:
            try:
                depth = float(value)
            except (TypeError, ValueError):
                continue
            if math.isfinite(depth) and depth > 0.0 and depth != -1.0:
                valid.append(depth)
        return valid

    def _avg(self, values):
        if not values:
            return None
        return sum(values) / len(values)

    def _log(self, message):
        if message != self.last_log:
            print(f"[TaskAuto] {message}")
            self.last_log = message
