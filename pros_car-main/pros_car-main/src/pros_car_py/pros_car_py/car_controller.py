import threading
import time
from datetime import datetime

import cv2

from pros_car_py.task_auto_controller import TaskAutoController
from pros_car_py.task_config import TASK_CONFIG


class CarController:
    def __init__(self, ros_communicator, nav_processing):
        self.ros_communicator = ros_communicator
        self.nav_processing = nav_processing
        self._auto_nav_thread = None
        self._stop_event = threading.Event()
        self._thread_running = False
        self._last_action_key = None

        self.task_auto_controller = TaskAutoController(
            ros_communicator=ros_communicator,
            nav_processing=nav_processing,
        )

        self.target_idx = 0
        self.target_list = [
            TASK_CONFIG["task1"]["observe_waypoint"],
            TASK_CONFIG["task2"]["bridge_entry"],
            TASK_CONFIG["task3"]["door_prepose"],
        ]

    def update_action(self, action_key):
        self.ros_communicator.publish_car_control(action_key)

    def manual_control(self, key):
        if key == "w":
            self.update_action("FORWARD")
        elif key == "s":
            self.update_action("BACKWARD")
        elif key == "a":
            self.update_action("LEFT_FRONT")
        elif key == "d":
            self.update_action("RIGHT_FRONT")
        elif key == "e":
            self.update_action("COUNTERCLOCKWISE_ROTATION")
        elif key == "r":
            self.update_action("CLOCKWISE_ROTATION")
        elif key == "z":
            self.update_action("STOP")
        elif key == "c":
            self._save_camera_image()
        elif key == "q":
            self.update_action("STOP")
            time.sleep(0.1)
            return True
        return False

    def auto_control(self, mode="manual_auto_nav", target=None, key=None):
        if key == "q":
            self.stop_auto_control()
            return True

        if not self._thread_running:
            self._stop_event.clear()
            self._last_action_key = None
            self._auto_nav_thread = threading.Thread(
                target=self.background_task,
                args=(self._stop_event, mode, target),
                daemon=True,
            )
            self._auto_nav_thread.start()
            self._thread_running = True

        return False

    def stop_auto_control(self):
        self.task_auto_controller.stop()
        if self._thread_running:
            self._stop_event.set()
            self._auto_nav_thread.join(timeout=2.0)
            self._thread_running = False
        self.nav_processing.reset_nav_process()
        self.ros_communicator.publish_car_control(
            "STOP", publish_rear=True, publish_front=True
        )

    def stop_nav(self):
        for _ in range(20):
            time.sleep(0.1)
            self.update_action("STOP")

    def background_task(self, stop_event, mode, target):
        if mode in TaskAutoController.TASK_MODES:
            self.task_auto_controller.start(mode)

        while not stop_event.is_set():
            action_key = self._choose_auto_action(mode)

            if not self._thread_running:
                action_key = "STOP"

            self._publish_action(action_key)

            if mode in TaskAutoController.TASK_MODES and self.task_auto_controller.is_done():
                break

            time.sleep(TASK_CONFIG["navigation"]["loop_period"])

        self._thread_running = False
        self.ros_communicator.publish_car_control(
            "STOP", publish_rear=True, publish_front=True
        )
        print("[background_task] Navigation stopped.")

    def _choose_auto_action(self, mode):
        if mode == "manual_auto_nav":
            action_key = self.nav_processing.get_action_from_nav2_plan_no_dynamic_p_2_p(
                goal_coordinates=None
            )
            if self.nav_processing.get_finish_flag():
                self.nav_processing.reset_nav_process()
            return action_key

        if mode == "target_auto_nav":
            current_target = self.target_list[self.target_idx]
            action_key = self.nav_processing.get_action_from_nav2_plan_no_dynamic_p_2_p(
                goal_coordinates=current_target
            )
            if self.nav_processing.get_finish_flag():
                self.nav_processing.reset_nav_process()
                self.target_idx = (self.target_idx + 1) % len(self.target_list)
            return action_key

        if mode == "custom_nav":
            return self.nav_processing.camera_nav()

        if mode in TaskAutoController.TASK_MODES:
            return self.task_auto_controller.step()

        return "STOP"

    def _publish_action(self, action_key):
        if action_key != self._last_action_key:
            print(action_key)
            self._last_action_key = action_key
        self.ros_communicator.publish_car_control(
            action_key, publish_rear=True, publish_front=True
        )

    def _save_camera_image(self):
        if self.ros_communicator.cv_image is None:
            print("No camera image available.")
            return
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        file_name = f"src/pros_car_py/images/car_image_{timestamp}.jpg"
        cv2.imwrite(file_name, self.ros_communicator.cv_image)

    def run(self, mode, target):
        pass
