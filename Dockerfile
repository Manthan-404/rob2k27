FROM osrf/ros:jazzy-desktop-full

ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-c"]

# Basic tools
RUN apt-get update && apt-get install -y \
    curl \
    gnupg \
    lsb-release \
    sudo \
    git \
    wget \
    python3-pip \
    python3-colcon-common-extensions \
    python3-rosdep \
    ros-dev-tools \
    && rm -rf /var/lib/apt/lists/*

# Gazebo Harmonic (gz-harmonic) + ROS-GZ bridge for Jazzy
RUN curl https://packages.osrfoundation.org/gazebo.gpg --output /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
       > /etc/apt/sources.list.d/gazebo-stable.list \
    && apt-get update && apt-get install -y \
       gz-harmonic \
       ros-jazzy-ros-gz \
       ros-jazzy-ros-gz-sim \
       ros-jazzy-ros-gz-bridge \
       ros-jazzy-ros-gz-image \
    && rm -rf /var/lib/apt/lists/*

# Dev user (matches common host UID 1000). The base image may already use this
# UID/GID (e.g. the "ubuntu" user), in which case reuse and rename it.
ARG USERNAME=dev
ARG USER_UID=1000
ARG USER_GID=1000
RUN set -eux; \
    if getent passwd "${USER_UID}" >/dev/null; then \
      old_user="$(getent passwd "${USER_UID}" | cut -d: -f1)"; \
      old_group="$(getent group "${USER_GID}" | cut -d: -f1)"; \
      if [ -n "${old_group}" ] && [ "${old_group}" != "${USERNAME}" ]; then \
        groupmod -n "${USERNAME}" "${old_group}"; \
      fi; \
      if [ "${old_user}" != "${USERNAME}" ]; then \
        usermod -l "${USERNAME}" -d "/home/${USERNAME}" -m "${old_user}"; \
      fi; \
    else \
      if ! getent group "${USER_GID}" >/dev/null; then \
        groupadd --gid "${USER_GID}" "${USERNAME}"; \
      fi; \
      useradd --uid "${USER_UID}" --gid "${USER_GID}" -m "${USERNAME}"; \
    fi; \
    echo "${USERNAME} ALL=(ALL) NOPASSWD:ALL" > "/etc/sudoers.d/${USERNAME}"; \
    chmod 0440 "/etc/sudoers.d/${USERNAME}"

# ROS2 env sourced for user
RUN echo "source /opt/ros/jazzy/setup.bash" >> /home/${USERNAME}/.bashrc \
    && echo "export GZ_VERSION=harmonic" >> /home/${USERNAME}/.bashrc \
    && printf '%s\n' 'source /opt/ros/jazzy/setup.bash' 'export GZ_VERSION=harmonic' > /etc/profile.d/ros2.sh \
    && chmod 0644 /etc/profile.d/ros2.sh

USER ${USERNAME}
WORKDIR /home/${USERNAME}/ws
CMD ["bash"]
