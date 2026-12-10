# ROS2 Jazzy + Gazebo Harmonic Setup (Docker)

## 0. First action (do now)

Open terminal. Run:

```bash
cd ~/robot_sim_setup
xhost +local:docker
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

Works on: Ubuntu 22.04 / 24.04 with Docker.

Why Docker (not native): ROS2 Jazzy native target = Ubuntu 24.04 (Noble). This PC = Ubuntu 22.04 (Jammy). Docker = clean, no system mess.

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

If NO NVIDIA GPU: open `docker-compose.yml`, delete the whole `deploy:` block (last 7 lines).

Time: ~5 min.

---

## 4. Build image

```bash
cd ~/robot_sim_setup
xhost +local:docker
docker compose build
```

Expected: build finish with `Successfully tagged robot-sim:jazzy-harmonic`.

Time: 15-30 min first time (download big). Later builds fast.

---

## 5. Run container

```bash
cd ~/robot_sim_setup
xhost +local:docker
docker compose up -d
docker compose exec robot_sim bash
```

Now inside container. Prompt look like `dev@...:~/ws$`.

Check ROS2:

```bash
echo $ROS_DISTRO
ros2 --version
```

Expected: `jazzy` and version printed.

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

Check from Terminal 2:

```bash
ros2 topic list
```

Expected: see `/clock` and other gz topics.

---

## 7. Daily use (after first setup)

Start:

```bash
cd ~/robot_sim_setup
xhost +local:docker
docker compose up -d
docker compose exec robot_sim bash
```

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
| Gazebo window not open | run `xhost +local:docker` on host, then retry |
| `could not connect to display` | check `echo $DISPLAY` on host; run `xhost +local:docker` |
| NVIDIA error on container start | remove `deploy:` block in `docker-compose.yml` if no NVIDIA GPU |
| `ros2: command not found` inside container | run `source /opt/ros/jazzy/setup.bash` |
| Build fail on apt | run `docker compose build --no-cache` |

---

## 9. File map

```
~/robot_sim_setup/
├── Dockerfile          # image: ROS2 Jazzy + Gazebo Harmonic
├── docker-compose.yml  # run config (GUI, GPU, volumes)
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
