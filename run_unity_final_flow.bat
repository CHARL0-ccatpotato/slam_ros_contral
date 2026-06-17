@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul

rem Unity Final Project launcher.
rem It follows the updated PDF order:
rem rosbridge -> Unity FinalProject scene -> SLAM or localization/navigation.

if /I "%~1"=="help" goto :usage
if /I "%~1"=="/?" goto :usage
if /I "%~1"=="algorithms" goto :algorithms

call :init_paths || exit /b 1

if /I "%~1"=="check" goto :check_only
if /I "%~1"=="mapping" goto :mapping_flow
if /I "%~1"=="final" goto :final_flow
if /I "%~1"=="stop" goto :stop_all

goto :menu

:usage
echo Usage:
echo   run_unity_final_flow.bat             Open menu
echo   run_unity_final_flow.bat check       Check paths, WSL, and Docker
echo   run_unity_final_flow.bat mapping     Start rosbridge, Unity, then SLAM
echo   run_unity_final_flow.bat final       Start final-run stack
echo   run_unity_final_flow.bat stop        Stop pros_app compose services
echo   run_unity_final_flow.bat algorithms  Show task1-3 algorithm choices
exit /b 0

:init_paths
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

set "PROS_APP_WIN=%ROOT%\pros_app-main\pros_app-main"
set "PROS_CAR_WIN=%ROOT%\pros_car-main\pros_car-main"
set "YOLO_WIN=%ROOT%\ros2_yolo_integration-main\ros2_yolo_integration-main"
set "UNITY_EXE=%ROOT%\pros_twin_unity_win_V5\pros_twin_unity_tsai_run\PROS Twin.exe"

call :require_dir "%PROS_APP_WIN%" "pros_app"
if errorlevel 1 exit /b 1
call :require_dir "%PROS_CAR_WIN%" "pros_car"
if errorlevel 1 exit /b 1
call :require_dir "%YOLO_WIN%" "ros2_yolo_integration"
if errorlevel 1 exit /b 1
call :require_file "%UNITY_EXE%" "PROS Twin.exe"
if errorlevel 1 exit /b 1

where wsl.exe >nul 2>nul
if errorlevel 1 (
    echo [ERROR] wsl.exe not found. Install WSL Ubuntu 22.04 first.
    exit /b 1
)

wsl.exe -e bash -lc "printf ok" >nul 2>nul
if errorlevel 1 (
    echo [ERROR] WSL is installed but cannot run bash.
    echo         Start Ubuntu once, finish account setup, then run this bat again.
    exit /b 1
)

for /f "usebackq delims=" %%I in (`wsl.exe wslpath -a "%PROS_APP_WIN%" 2^>nul`) do set "PROS_APP_WSL=%%I"
for /f "usebackq delims=" %%I in (`wsl.exe wslpath -a "%PROS_CAR_WIN%" 2^>nul`) do set "PROS_CAR_WSL=%%I"
for /f "usebackq delims=" %%I in (`wsl.exe wslpath -a "%YOLO_WIN%" 2^>nul`) do set "YOLO_WSL=%%I"

if not defined PROS_APP_WSL (
    echo [ERROR] Could not convert Windows paths to WSL paths.
    exit /b 1
)

exit /b 0

:require_dir
if not exist "%~1\" (
    echo [ERROR] Missing directory: %~2
    echo         %~1
    exit /b 1
)
exit /b 0

:require_file
if not exist "%~1" (
    echo [ERROR] Missing file: %~2
    echo         %~1
    exit /b 1
)
exit /b 0

:menu
cls
echo ============================================================
echo  Unity Final Project flow
echo ============================================================
echo  1. Check environment
echo  2. Mapping flow: rosbridge -^> Unity -^> SLAM
echo  3. Final run flow: rosbridge -^> Unity -^> localization/Nav2 -^> YOLO -^> car
echo  4. Start rosbridge only
echo  5. Start Unity only
echo  6. Start SLAM only
echo  7. Store SLAM map
echo  8. Start localization + navigation only
echo  9. Start YOLO shell
echo 10. Start pros_car shell
echo 11. Open Foxglove Web
echo 12. Show task1-3 algorithms
echo 13. Stop pros_app compose services
echo  Q. Quit
echo.
set /p "OPT=Select: "

if /I "%OPT%"=="1" (call :check_only & pause & goto :menu)
if /I "%OPT%"=="2" (call :mapping_flow & pause & goto :menu)
if /I "%OPT%"=="3" (call :final_flow & pause & goto :menu)
if /I "%OPT%"=="4" (call :start_rosbridge & pause & goto :menu)
if /I "%OPT%"=="5" (call :start_unity & pause & goto :menu)
if /I "%OPT%"=="6" (call :start_slam & pause & goto :menu)
if /I "%OPT%"=="7" (call :store_map & pause & goto :menu)
if /I "%OPT%"=="8" (call :start_localization & pause & goto :menu)
if /I "%OPT%"=="9" (call :start_yolo & pause & goto :menu)
if /I "%OPT%"=="10" (call :start_car & pause & goto :menu)
if /I "%OPT%"=="11" (call :open_foxglove & pause & goto :menu)
if /I "%OPT%"=="12" (call :algorithms & pause & goto :menu)
if /I "%OPT%"=="13" (call :stop_all & pause & goto :menu)
if /I "%OPT%"=="Q" exit /b 0
goto :menu

:check_only
echo [PATH] Root:      %ROOT%
echo [PATH] pros_app:  %PROS_APP_WIN%
echo [PATH] pros_car:  %PROS_CAR_WIN%
echo [PATH] YOLO:      %YOLO_WIN%
echo [PATH] Unity:     %UNITY_EXE%
echo [WSL]  pros_app:  %PROS_APP_WSL%
echo [WSL]  pros_car:  %PROS_CAR_WSL%
echo [WSL]  YOLO:      %YOLO_WSL%
echo.
echo [CHECK] Docker from WSL:
wsl.exe -e bash -lc "docker version >/dev/null 2>&1 && echo Docker OK || echo Docker not reachable. Start Docker Desktop and enable WSL integration."
echo.
echo [CHECK] Running containers:
wsl.exe -e bash -lc "docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' 2>/dev/null || true"
exit /b 0

:mapping_flow
echo [FLOW] Mapping flow from PDF update:
echo        1. Start rosbridge.
echo        2. Start Unity in Windows.
echo        3. In Unity, choose FINAL PROJECT, set Car Mode to AI ROS2, wait until scene/map is ready.
echo        4. Return here, then start SLAM.
echo.
call :start_rosbridge
call :start_unity
echo.
pause
call :start_slam
echo.
echo [NEXT] Drive/scan the map. When the map is good, run menu item 7 Store SLAM map.
echo        After saving map, run menu item 13 Stop, then menu item 8 localization/navigation.
exit /b 0

:final_flow
echo [FLOW] Final scoring run:
echo        rosbridge -^> Unity FINAL PROJECT -^> localization/Nav2 -^> YOLO -^> pros_car.
echo.
call :start_rosbridge
call :start_unity
echo.
echo [ACTION] In Unity:
echo          - Login if needed.
echo          - Select FINAL PROJECT or the required scoring scene.
echo          - Set Car Mode to AI ROS2.
echo          - Set Arm Mode to AI ROS2 when using the gripper/door task.
echo          - Wait until the scene has initialized.
echo.
pause
call :start_localization
call :start_yolo
call :start_car
echo.
echo [ACTION] In the YOLO terminal:
echo          r
echo          ros2 run yolo_example_pkg yolo_node
echo.
echo [ACTION] In the pros_car terminal:
echo          r
echo          ros2 run pros_car_py robot_control
echo.
echo [MODE] Run tasks from pros_car robot_control:
echo        Auto Navigation -^> task1 / task2 / task3 / all_tasks
echo        Use task_config.py to tune waypoints, timing, and arm sequences.
exit /b 0

:start_rosbridge
echo [START] rosbridge / foxglove_bridge.
wsl.exe -e bash -lc "cd '%PROS_APP_WSL%' && docker compose -f ./docker/compose/docker-compose_rosbridge_server.yml up -d"
if errorlevel 1 (
    echo [ERROR] Failed to start docker-compose_rosbridge_server.yml
    exit /b 1
)
call :wait_tcp_port 9090 40
if errorlevel 1 (
    echo [ERROR] rosbridge port 9090 did not open in time.
    echo         Check Docker Desktop and run: run_unity_final_flow.bat check
    exit /b 1
)
start "01 pros_app rosbridge logs" cmd /k wsl.exe -e bash -lc "cd '%PROS_APP_WSL%' && docker compose -f ./docker/compose/docker-compose_rosbridge_server.yml logs -f"
echo [STARTED] rosbridge / foxglove_bridge.
echo           Foxglove WebSocket: ws://localhost:8765
echo           Rosbridge fallback: ws://localhost:9090
exit /b 0

:start_unity
echo [START] Unity Windows executable.
start "PROS Twin Unity" "%UNITY_EXE%"
exit /b 0

:start_slam
call :start_wsl "02 pros_app SLAM Unity" "%PROS_APP_WSL%" "./slam_unity.sh"
echo [STARTED] SLAM Unity window.
exit /b 0

:store_map
call :start_wsl "03 pros_app store map" "%PROS_APP_WSL%" "./store_map.sh"
echo [STARTED] Store map window. Wait for success.
exit /b 0

:start_localization
call :start_wsl "04 pros_app localization nav" "%PROS_APP_WSL%" "./localization_unity.sh"
echo [STARTED] Localization + Nav2 Unity window.
exit /b 0

:start_yolo
set "YOLO_SCRIPT=./yolo_activate.sh"
set /p "USE_CU128=Use yolo_activate_cu128.sh for RTX 50 series CUDA issue? [y/N]: "
if /I "%USE_CU128%"=="Y" set "YOLO_SCRIPT=./yolo_activate_cu128.sh"
call :start_wsl "05 YOLO shell" "%YOLO_WSL%" "%YOLO_SCRIPT%"
echo [STARTED] YOLO shell.
echo           Then type: r
echo           Then type: ros2 run yolo_example_pkg yolo_node
exit /b 0

:start_car
call :start_wsl "06 pros_car shell" "%PROS_CAR_WSL%" "./car_control.sh"
echo [STARTED] pros_car shell.
echo           Then type: r
echo           Then type: ros2 run pros_car_py robot_control
exit /b 0

:open_foxglove
echo [OPEN] Foxglove Web.
echo        Use ws://localhost:8765 for foxglove_bridge.
echo        Use ws://localhost:9090 for Rosbridge if needed.
start "" "https://app.foxglove.dev/"
exit /b 0

:start_wsl
start "%~1" cmd /k wsl.exe -e bash -lc "cd '%~2' && %~3"
exit /b 0

:wait_tcp_port
set "WAIT_PORT=%~1"
set "WAIT_SECONDS=%~2"
powershell -NoProfile -Command "$deadline=(Get-Date).AddSeconds(%WAIT_SECONDS%); do { $ok=(Test-NetConnection -ComputerName 127.0.0.1 -Port %WAIT_PORT% -WarningAction SilentlyContinue).TcpTestSucceeded; if ($ok) { exit 0 }; Start-Sleep -Milliseconds 500 } while ((Get-Date) -lt $deadline); exit 1"
exit /b %ERRORLEVEL%

:stop_all
echo [STOP] Stopping known pros_app docker compose services.
call :compose_down docker-compose_rosbridge_server.yml
call :compose_down docker-compose_slam_unity.yml
call :compose_down docker-compose_store_map.yml
call :compose_down docker-compose_localization_unity.yml
call :compose_down docker-compose_navigation_unity.yml
call :compose_down docker-compose_robot_unity.yml
echo [STOP] Done. Close YOLO/pros_car terminals or press Ctrl+C inside them if still running.
exit /b 0

:compose_down
echo   down %~1
wsl.exe -e bash -lc "cd '%PROS_APP_WSL%' && (docker compose -f './docker/compose/%~1' down --timeout 0 || docker-compose -f './docker/compose/%~1' down --timeout 0 || true)" >nul 2>nul
exit /b 0

:algorithms
echo ============================================================
echo  Task1-3 algorithm choices
echo ============================================================
echo  Task 1 Bear observe/recovery:
echo    Nav2 to bear area, YOLO detection.pt finds bear, visual servo to 1.0m.
echo    Stop 5 seconds, then Nav2 return to captured start pose.
echo.
echo  Task 2 Bridge/bear pickup/recovery:
echo    Nav2 to bridge entry, depth/LiDAR bridge centerline alignment.
echo    Ascend bridge, YOLO detection.pt finds bear, scripted arm pickup.
echo    Descend bridge, then Nav2 return to captured start pose.
echo.
echo  Model use:
echo    detection.pt: bear / knob
echo    segmentation.pt: bridge / road, optional for future bridge-road segmentation
echo.
echo  Task 3 Locate/Observe/Unlock/Clear:
echo    Nav2 to door pre-pose + YOLO visual servoing for final alignment.
echo    Use /yolo/target_info: found, distance, delta_x.
echo    Use URDF/TF + arm IK or manual arm sequence for unlock, then push clear.
echo.
echo  Implemented modes:
echo    robot_control -^> Auto Navigation -^> task1 / task2 / task3 / all_tasks
echo.
echo  See TASK1_3_ALGORITHM_PLAN.md for the implementation mapping.
exit /b 0
