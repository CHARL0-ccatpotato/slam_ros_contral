"""Task waypoint and timing configuration for the Unity final project.

Tune the map coordinates with Foxglove after localization is stable. The
defaults are the original demo points that already existed in car_controller.py,
so the task modes can run immediately, but scoring runs should be calibrated.
"""

TASK_CONFIG = {
    "navigation": {
        "loop_period": 0.05,
        "observe_seconds": 5.0,
    },
    "visual_servo": {
        "pixel_tolerance": 120.0,
        "target_distance_m": 1.0,
        "lost_target_action": "CLOCKWISE_ROTATION_SLOW",
    },
    "nav_safety": {
        "front_stop_m": 0.65,
    },
    "bridge": {
        "align_seconds": 2.0,
        "ascend_seconds": 4.0,
        "top_wait_seconds": 1.0,
        "descend_seconds": 4.0,
        "front_clearance_m": 0.8,
        "center_deadband_m": 0.35,
    },
    "task1": {
        "observe_waypoint": [1.7767737438696485, 0.5950722071120281],
        "bear_distance_m": 1.0,
    },
    "task2": {
        "bridge_entry": [0.8260680142583396, 0.3680859756883057],
        "bridge_exit": [0.8628302031778465, 2.7205742193039844],
        "bear_distance_m": 0.75,
        "bridge_pick_sequence_deg": [
            {"positions": [90, 30, 160, 180, 70], "duration": 0.8},
            {"positions": [90, 45, 120, 150, 70], "duration": 0.8},
            {"positions": [90, 45, 120, 150, 10], "duration": 0.8},
            {"positions": [90, 30, 160, 180, 10], "duration": 0.8},
        ],
    },
    "task3": {
        "door_prepose": [3.202388878639925, 3.893176401328583],
        "unlock_sequence_deg": [
            {"positions": [90, 30, 160, 180, 70], "duration": 0.8},
            {"positions": [90, 45, 120, 150, 70], "duration": 0.8},
            {"positions": [90, 55, 105, 135, 10], "duration": 1.0},
            {"positions": [90, 45, 120, 150, 10], "duration": 0.8},
            {"positions": [90, 30, 160, 180, 70], "duration": 0.8},
        ],
        "clear_seconds": 3.0,
    },
}
