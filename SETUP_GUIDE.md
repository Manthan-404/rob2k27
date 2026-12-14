# ROS2 Jazzy + Gazebo Harmonic Setup (Docker)

## 0. First action (do now)

Open terminal. Run:

```bash
cd ~/robot_sim_setup
docker compose build
```

If `docker compose build` say "permission denied" on docker.sock, do Step 1 first.

---

## 1. Fix Docker permission (only if needed)

Symptom: `permission denied while trying to connect to the docker API at unix:///var/run/docker.sock`

Run:

```bash
sudo usermod -aG docker $USER
newgrp docker
docker ps
```

Expected: `docker ps` show table (even empty). No permission error.

Next: go back to Step 0.

Time: ~2 min (+ logout/login if `newgrp` not enough).

---

## 2. What this setup give

- ROS2 Jazzy (desktop-full)
- Gazebo Harmonic (`gz-harmonic`)
- ROS-GZ bridge (`ros-jazzy-ros-gz`)
- Shared workspace: `./ws` on host = `/home/dev/ws` in container
- GUI support (X11)
- GPU: iGPU (AMD/Intel) by default; NVIDIA dGPU opt-in via `docker-compose.nvidia.yml`

Works on: Ubuntu 22.04 / 24.04 with Docker.

Why Docker (not native): ROS2 Jazzy native target = Ubuntu 24.04 (Noble). Docker works on both 22.04 and 24.04 = clean, no system mess.

---

## 3. Prereqs (install once)

### 3.1 Docker Engine + Compose plugin

Check:

```bash
docker --version
docker compose version
```

If missing, install:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
newgrp docker
```

Time: ~10 min.

### 3.2 NVIDIA GPU (optional, only if NVIDIA card)

Check:

```bash
nvidia-smi
```

If `nvidia-smi` work, install NVIDIA container toolkit:

```bash
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
  sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

GPU modes: the default `docker-compose.yml` passes the iGPU (`/dev/dri`) to the
container, so Gazebo uses the low-power GPU and the NVIDIA card stays off.
After installing the toolkit above, run heavy sims on the dGPU with:

```bash
docker compose -f docker-compose.yml -f docker-compose.nvidia.yml up -d --force-recreate
```

Switch back to the iGPU with:

```bash
docker compose up -d --force-recreate
```

There is no automatic iGPU↔dGPU switching inside the container — pick the mode
when you start it.

Time: ~5 min.

---

## 4. Build image

```bash
cd ~/robot_sim_setup
docker compose build
```

Expected: build finish with `Successfully tagged robot-sim:jazzy-harmonic`.

Time: 15-30 min first time (download big). Later builds fast.

---

## 5. Run container

```bash
cd ~/robot_sim_setup
docker compose up -d
docker compose exec robot_sim bash
```

Now inside container. Prompt look like `dev@...:~/ws$`.

Check ROS2:

```bash
echo $ROS_DISTRO
ros2 pkg list | wc -l
```

Expected: `jazzy` and a package count (e.g. 340).

Check Gazebo:

```bash
gz sim --version
```

Expected: Harmonic version printed.

---

## 6. Test (prove it work)

### Test A — Gazebo GUI

Inside container:

```bash
gz sim shapes.sdf
```

Expected: Gazebo window open with shapes.

Close window. Then:

### Test B — ROS2 talker/listener

Terminal 1 (inside container):

```bash
ros2 run demo_nodes_cpp talker
```

Terminal 2 (new terminal on host):

```bash
cd ~/robot_sim_setup
docker compose exec robot_sim bash
ros2 run demo_nodes_cpp listener
```

Expected: listener print "I heard: [Hello World: N]".

Stop both with `Ctrl+C`.

### Test C — ROS2 + Gazebo bridge

Terminal 1:

```bash
ros2 launch ros_gz_sim gz_sim.launch.py gz_args:=empty.sdf
```

Expected: Gazebo open + ROS2 nodes active.

Terminal 2 — bridge Gazebo's clock into ROS (the launch file does not do this itself):

```bash
ros2 run ros_gz_bridge parameter_bridge "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock"
```

Check from Terminal 3:

```bash
ros2 topic list | grep clock
ros2 topic echo /clock --once
```

Expected: `/clock` listed and a clock message printed.

---

## 7. Daily use (after first setup)

Start:

```bash
cd ~/robot_sim_setup
docker compose up -d
docker compose exec robot_sim bash
```

No `xhost` change is needed: compose forwards `DISPLAY`, `XAUTHORITY` and
`XDG_RUNTIME_DIR` from the logged-in Wayland/Xwayland session. If the Gazebo
window does not appear, check those three variables on the host and recreate
the container so it picks up the current X cookie.

GPU: the default is the iGPU. For the NVIDIA dGPU (after toolkit install):

```bash
docker compose -f docker-compose.yml -f docker-compose.nvidia.yml up -d --force-recreate
```

Back to the iGPU: `docker compose up -d --force-recreate`.

Stop:

```bash
exit                  # leave container shell
docker compose down   # stop container (from host, inside ~/robot_sim_setup)
```

Code live in `~/robot_sim_setup/ws/src` on host. Edit with any editor on host. Build/run inside container.

Build workspace (inside container):

```bash
cd ~/ws
colcon build --symlink-install
source install/setup.bash
```

---

## 8. Quick fixes

| Problem | Fix |
|---|---|
| `permission denied` on docker.sock | Step 1 |
| Gazebo window not open | check `echo $DISPLAY $XAUTHORITY` on host, then `docker compose up -d --force-recreate` |
| `could not connect to display` | the X cookie file is not reachable: verify `$XAUTHORITY` exists and is inside `$XDG_RUNTIME_DIR`, then recreate the container |
| NVIDIA error on container start | run plain `docker compose up -d` (iGPU), or install the toolkit before using the nvidia override |
| `ros2: command not found` inside container | run `source /opt/ros/jazzy/setup.bash` |
| Build fail on apt | run `docker compose build --no-cache` |

---

## 9. File map

```
~/robot_sim_setup/
├── Dockerfile          # image: ROS2 Jazzy + Gazebo Harmonic
├── docker-compose.yml  # run config (GUI, iGPU, volumes)
├── docker-compose.nvidia.yml  # opt-in override for the NVIDIA dGPU
├── .gitignore
├── SETUP_GUIDE.md      # this file
└── ws/
    └── src/            # put ROS2 packages here
```

---

## 10. Native install (only for Ubuntu 24.04 Noble)

Skip this on Ubuntu 22.04. Use Docker above.

If PC = Ubuntu 24.04:

```bash
# ROS2 Jazzy
sudo apt update && sudo apt install -y software-properties-common curl
sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o /usr/share/keyrings/ros-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null
sudo apt update
sudo apt install -y ros-jazzy-desktop ros-dev-tools

# Gazebo Harmonic
sudo curl https://packages.osrfoundation.org/gazebo.gpg --output /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/gazebo-stable.list > /dev/null
sudo apt update
sudo apt install -y gz-harmonic ros-jazzy-ros-gz

# Env
echo "source /opt/ros/jazzy/setup.bash" >> ~/.bashrc
source ~/.bashrc
```

Time: ~20-30 min.

---

## 11. ABU Robocon 2027 field map

The field package lives in `ws/src/robocon_2027_field`. `world/` and `models/`
are generated; do not hand-edit them.

Regenerate after changing dimensions or `config/field_params.yaml` (inside the
container):

```bash
cd ~/ws/src/robocon_2027_field
python3 tools/generate_field.py
cd ~/ws
colcon build --symlink-install --packages-select robocon_2027_field
source install/setup.bash
```

Run with the Gazebo GUI (default) or headless:

```bash
ros2 launch robocon_2027_field robocon_2027_field.launch.py
ros2 launch robocon_2027_field robocon_2027_field.launch.py gui:=false
```

The launch spawns the 40 Earth Blocks, 12 Sky Blocks and one Mustika at the
initial poses. Check:

```bash
gz model --list | grep -cE 'earth_(red|blue)_'   # 40
gz model --list | grep -c sky_r                  # 12
gz model -m mustika -p                           # z = 0.554083
```

`config/field_params.yaml` holds the only simulation assumptions: the
Storage Area visual toggle, the optional Ground Shared Area grid decals, block
and ball RGB approximations, the Earth Block packing layout, and the physics
engine/step/friction/restitution values. Document dimensions and Rulebook §14
colours are hard-coded from `map.txt` and the PDFs, not from this file.

`spawn_game_objects.py` keeps only the initial match set. Spare-Mustika refill
(Rulebook V1.1 §3.6.6) belongs to the separate game-manager node, not the world
file (map.txt §9).
