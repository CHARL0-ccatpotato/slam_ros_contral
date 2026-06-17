#!/bin/bash

ARCH=$(uname -m)
OS=$(uname -s)
IMAGE="ghcr.io/screamlab/pros_car_docker_image:latest"

PORT_ARGS=()
if [ "$1" = "--port" ] && [ -n "$2" ] && [ -n "$3" ]; then
    PORT_ARGS=(-p "$2:$3")
    shift 3
fi

VOLUME_ARGS=(
    -v "$(pwd)/src:/workspaces/src"
    -v "$(pwd)/launch:/workspaces/launch"
)

DEVICE_ARGS=()
if [ -e /dev/usb_front_wheel ]; then
    DEVICE_ARGS+=(--device=/dev/usb_front_wheel)
fi
if [ -e /dev/usb_rear_wheel ]; then
    DEVICE_ARGS+=(--device=/dev/usb_rear_wheel)
fi
if [ -e /dev/usb_robot_arm ]; then
    DEVICE_ARGS+=(--device=/dev/usb_robot_arm)
fi

GPU_ARGS=()
USE_GPU=false
if [ "$OS" = "Linux" ]; then
    if [ -f "/etc/nv_tegra_release" ]; then
        GPU_ARGS=(--runtime=nvidia)
        USE_GPU=true
    elif docker info --format '{{json .}}' | grep -q '"Runtimes".*nvidia'; then
        GPU_ARGS=(--gpus all)
        USE_GPU=true
    fi
fi

BASE_ARGS=(
    --network compose_my_bridge_network
    "${PORT_ARGS[@]}"
    "${DEVICE_ARGS[@]}"
    --env-file .env
    "${VOLUME_ARGS[@]}"
)

echo "Detected OS: $OS, Architecture: $ARCH"
echo "GPU Flags: ${GPU_ARGS[*]}"

run_container() {
    docker run -it --rm \
        "${BASE_ARGS[@]}" \
        "$@" \
        "$IMAGE" \
        /bin/bash -lc "echo 'alias r=\"cd /workspaces && colcon build && source ./install/setup.bash\"' >> ~/.bashrc; cd /workspaces; exec /bin/bash -i"
}

if [ "$ARCH" = "aarch64" ]; then
    echo "Detected architecture: arm64"
    if [ "${#GPU_ARGS[@]}" -gt 0 ]; then
        run_container "${GPU_ARGS[@]}"
    else
        run_container --runtime=nvidia
    fi
elif [ "$ARCH" = "x86_64" ] || { [ "$ARCH" = "arm64" ] && [ "$OS" = "Darwin" ]; }; then
    echo "Detected architecture: amd64 or macOS arm64"

    if [ "$OS" = "Darwin" ]; then
        echo "Running Docker on macOS without GPU support..."
        run_container
    else
        if [ "$USE_GPU" = true ]; then
            echo "Testing Docker run with GPU..."
            if docker run --rm "${GPU_ARGS[@]}" "$IMAGE" /bin/bash -c "echo GPU test" >/dev/null 2>&1; then
                echo "Trying to run with GPU support..."
                run_container "${GPU_ARGS[@]}"
                exit $?
            fi
            echo "GPU not supported or failed, falling back to CPU mode..."
        fi
        run_container
    fi
else
    echo "Unsupported architecture: $ARCH"
    exit 1
fi
