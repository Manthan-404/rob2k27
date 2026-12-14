#!/usr/bin/env python3
"""Spawn the dynamic ABU Robocon 2027 game objects into the Gazebo world.

The static field is loaded from world/robocon_2027_field.sdf.  This node spawns
the 40 Earth Blocks, 12 Sky Blocks and one Mustika at the initial poses given in
map.txt.  Keeping them out of the world file lets reset/retry logic respawn them
later.

Run through launch/robocon_2027_field.launch.py, or directly:

    ros2 run robocon_2027_field spawn_game_objects.py --ros-args \
        -p world:=robocon_2027_field
"""

from __future__ import annotations

import math
import os
import sys

import rclpy
import yaml
from geometry_msgs.msg import Pose
from rclpy.node import Node
from ros_gz_interfaces.srv import SpawnEntity

EARTH_MM = 350.0
SKY_MM = 200.0
MUSTIKA_RADIUS_MM = 105.0
MUSTIKA_Z_MM = 554.083

# map.txt 3.2: Storage Areas, 2000 (X) x 1000 (Y), flush in the North corners.
STORAGE_Y = (4500.0, 5500.0)
STORAGE_X = {"red": (-5500.0, -3500.0), "blue": (3500.0, 5500.0)}

# map.txt 8: 12 Sky Blocks, light-yellow cells, red half direction.
SKY_BLOCKS = (
    ("sky_r0c0", -400.0, -3850.0, "+Y"),
    ("sky_r0c2", 0.0, -3850.0, "+Y"),
    ("sky_r0c4", 400.0, -3850.0, "-Y"),
    ("sky_r1c1", -200.0, -4050.0, "+X"),
    ("sky_r1c3", 200.0, -4050.0, "-X"),
    ("sky_r2c0", -400.0, -4250.0, "-Y"),
    ("sky_r2c4", 400.0, -4250.0, "+Y"),
    ("sky_r3c1", -200.0, -4450.0, "-X"),
    ("sky_r3c3", 200.0, -4450.0, "+X"),
    ("sky_r4c0", -400.0, -4650.0, "+Y"),
    ("sky_r4c2", 0.0, -4650.0, "-Y"),
    ("sky_r4c4", 400.0, -4650.0, "-Y"),
)

# map.txt 7 / 8: approximate product colours, marked [ASSUME].
EARTH_RED_RGB = (235, 40, 40)
EARTH_BLUE_RGB = (60, 80, 190)
SKY_RED_RGB = (240, 50, 45)
SKY_BLUE_RGB = (35, 45, 120)


def m(value_mm: float) -> float:
    return value_mm / 1000.0


def load_assumptions():
    """Read config/field_params.yaml from the installed package share."""
    try:
        from ament_index_python.packages import get_package_share_directory

        path = os.path.join(
            get_package_share_directory("robocon_2027_field"),
            "config",
            "field_params.yaml",
        )
        with open(path, encoding="utf-8") as stream:
            params = yaml.safe_load(stream) or {}
        return params.get("assumptions", {})
    except Exception:  # noqa: BLE001 - keep standalone use working
        return {}


def f(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".") or "0"


def rgb(values):
    return " ".join(f(v / 255.0) for v in values) + " 1"


def material(values, specular=0.04):
    return (
        "<material>"
        f"<ambient>{rgb(tuple(0.8 * v for v in values))}</ambient>"
        f"<diffuse>{rgb(values)}</diffuse>"
        f"<specular>{f(specular)} {f(specular)} {f(specular)} 1</specular>"
        "<emissive>0 0 0 1</emissive>"
        "</material>"
    )


def wrap_sdf(model_xml: str) -> str:
    """Wrap a <model> in <sdf> so gz::sdf::readString accepts it.

    The create service parses the request string with sdf::readString, which
    requires an <sdf> document; a bare <model> root is rejected even though the
    service still answers success=true.
    """
    return f'<sdf version="1.11">{model_xml}</sdf>'


def earth_sdf(values, mu=0.5):
    size = m(EARTH_MM)
    inertia = 0.6 * size * size / 6.0  # 0.01225 kg m^2 for a 0.35 m cube
    return f"""
<model name="earth_block">
  <static>false</static>
  <self_collide>false</self_collide>
  <link name="link">
    <inertial>
      <mass>0.6</mass>
      <inertia>
        <ixx>{f(inertia)}</ixx><ixy>0</ixy><ixz>0</ixz>
        <iyy>{f(inertia)}</iyy><iyz>0</iyz>
        <izz>{f(inertia)}</izz>
      </inertia>
    </inertial>
    <collision name="collision">
      <geometry><box><size>{f(size)} {f(size)} {f(size)}</size></box></geometry>
      <surface>
        <friction><ode><mu>{f(mu)}</mu><mu2>{f(mu)}</mu2></ode></friction>
        <bounce><restitution_coefficient>0.0</restitution_coefficient></bounce>
      </surface>
    </collision>
    <visual name="visual">
      <geometry><box><size>{f(size)} {f(size)} {f(size)}</size></box></geometry>
      {material(values)}
    </visual>
  </link>
</model>
"""


def sky_sdf(mu=0.5):
    size = m(SKY_MM)
    half = size / 2.0
    inertia = 0.22 * size * size / 6.0  # 0.001467 kg m^2
    return f"""
<model name="sky_block">
  <static>false</static>
  <self_collide>false</self_collide>
  <link name="link">
    <inertial>
      <mass>0.22</mass>
      <inertia>
        <ixx>{f(inertia)}</ixx><ixy>0</ixy><ixz>0</ixz>
        <iyy>{f(inertia)}</iyy><iyz>0</iyz>
        <izz>{f(inertia)}</izz>
      </inertia>
    </inertial>
    <collision name="collision">
      <geometry><box><size>{f(size)} {f(size)} {f(size)}</size></box></geometry>
      <surface>
        <friction><ode><mu>{f(mu)}</mu><mu2>{f(mu)}</mu2></ode></friction>
        <bounce><restitution_coefficient>0.0</restitution_coefficient></bounce>
      </surface>
    </collision>
    <visual name="red_half">
      <pose>0 0 {f(half / 2.0)} 0 0 0</pose>
      <geometry><box><size>{f(size)} {f(size)} {f(half)}</size></box></geometry>
      {material(SKY_RED_RGB)}
    </visual>
    <visual name="blue_half">
      <pose>0 0 -{f(half / 2.0)} 0 0 0</pose>
      <geometry><box><size>{f(size)} {f(size)} {f(half)}</size></box></geometry>
      {material(SKY_BLUE_RGB)}
    </visual>
  </link>
</model>
"""


def mustika_sdf(mu=0.55, restitution=0.2, rolling_friction=0.02, angular_damping=0.15):
    radius = m(MUSTIKA_RADIUS_MM)
    inertia = (2.0 / 3.0) * 0.27 * radius * radius  # thin shell, 0.00198
    return f"""
<model name="mustika">
  <static>false</static>
  <self_collide>false</self_collide>
  <link name="link">
    <inertial>
      <mass>0.27</mass>
      <inertia>
        <ixx>{f(inertia)}</ixx><ixy>0</ixy><ixz>0</ixz>
        <iyy>{f(inertia)}</iyy><iyz>0</iyz>
        <izz>{f(inertia)}</izz>
      </inertia>
    </inertial>
    <velocity_decay>
      <linear>0.0</linear>
      <angular>{f(angular_damping)}</angular>
    </velocity_decay>
    <collision name="collision">
      <geometry><sphere><radius>{f(radius)}</radius></sphere></geometry>
      <surface>
        <friction>
          <ode><mu>{f(mu)}</mu><mu2>{f(mu)}</mu2></ode>
          <bullet>
            <friction>{f(mu)}</friction>
            <friction2>{f(mu)}</friction2>
            <rolling_friction>{f(rolling_friction)}</rolling_friction>
          </bullet>
        </friction>
        <bounce><restitution_coefficient>{f(restitution)}</restitution_coefficient></bounce>
        <contact>
          <ode><kp>100000</kp><kd>1</kd></ode>
        </contact>
      </surface>
    </collision>
    <visual name="visual">
      <geometry>
        <mesh><uri>model://robocon_2027_field/meshes/mustika.obj</uri></mesh>
      </geometry>
      <material>
        <ambient>1 1 1 1</ambient>
        <diffuse>1 1 1 1</diffuse>
        <specular>0.1 0.1 0.1 1</specular>
        <pbr>
          <metal>
            <albedo_map>model://robocon_2027_field/materials/textures/mustika_albedo.png</albedo_map>
            <metalness>0.0</metalness>
            <roughness>0.7</roughness>
          </metal>
        </pbr>
      </material>
    </visual>
  </link>
</model>
"""


def quat_for_red_direction(direction: str):
    """Rotation taking model +Z to a horizontal direction (red half)."""
    c = math.cos(math.pi / 4.0)
    s = math.sin(math.pi / 4.0)
    return {
        "+Y": (-s, 0.0, 0.0, c),
        "-Y": (s, 0.0, 0.0, c),
        "+X": (0.0, s, 0.0, c),
        "-X": (0.0, -s, 0.0, c),
    }[direction]


class Spawner(Node):
    def __init__(self):
        super().__init__("robocon_2027_field_spawner")
        self.declare_parameter("world", "robocon_2027_field")
        self.declare_parameter("spawn_delay", 0.0)
        self.world = self.get_parameter("world").value
        self.spawn_delay = float(self.get_parameter("spawn_delay").value)
        self.client = None

        assumptions = load_assumptions()
        earth = assumptions.get("earth_block_rgb", {})
        sky = assumptions.get("sky_block_rgb", {})
        physics = assumptions.get("physics", {})
        layout = assumptions.get("earth_block_layout", {})
        self.spawn_earth_blocks = bool(assumptions.get("spawn_earth_blocks", False))
        self.earth_rgb = {
            "red": tuple(earth.get("red", EARTH_RED_RGB)),
            "blue": tuple(earth.get("blue", EARTH_BLUE_RGB)),
        }
        self.sky_red_rgb = tuple(sky.get("red", SKY_RED_RGB))
        self.sky_blue_rgb = tuple(sky.get("blue", SKY_BLUE_RGB))
        self.mu_cardboard = float(physics.get("mu_cardboard_plywood", 0.42))
        self.mu_mustika = float(physics.get("mu_mustika", 0.55))
        self.mustika_restitution = float(physics.get("mustika_restitution", 0.2))
        self.mustika_rolling_friction = float(
            physics.get("mustika_rolling_friction", 0.02)
        )
        self.mustika_angular_damping = float(
            physics.get("mustika_angular_damping", 0.15)
        )
        self.sky_clearance = float(assumptions.get("sky_spawn_clearance_mm", 1.0))
        self.layout = (
            int(layout.get("columns", 5)),
            int(layout.get("rows", 2)),
            int(layout.get("layers", 2)),
        )

    def connect(self):
        candidates = []
        for name, types in self.get_service_names_and_types():
            if name.startswith("/world/") and name.endswith("/create"):
                if any("ros_gz_interfaces/srv/SpawnEntity" in t for t in types):
                    candidates.append(name)
        candidates.sort()
        preferred = f"/world/{self.world}/create"
        service = preferred if preferred in candidates else (
            candidates[0] if candidates else preferred
        )
        self.client = self.create_client(SpawnEntity, service)
        self.get_logger().info(f"using spawn service {service}")
        if not self.client.wait_for_service(timeout_sec=120.0):
            raise RuntimeError(f"service {service} did not become available")
        if self.spawn_delay > 0.0:
            self.get_logger().info(
                f"waiting {self.spawn_delay:.1f} s for the world to settle"
            )
            # A wall-clock delay is acceptable here: this node runs once at
            # launch, before the game manager starts.
            import time
            time.sleep(self.spawn_delay)

    def earth_positions(self, team):
        """Pack the layout into the team's Storage Area, centred with equal margins."""
        columns, rows, layers = self.layout
        x0, x1 = STORAGE_X[team]
        y0, y1 = STORAGE_Y
        margin_x = ((x1 - x0) - columns * EARTH_MM) / 2.0
        margin_y = ((y1 - y0) - rows * EARTH_MM) / 2.0
        xs = [
            x0 + margin_x + EARTH_MM / 2.0 + column * EARTH_MM
            for column in range(columns)
        ]
        if team == "blue":
            xs.reverse()  # mirror Red's column order in X
        for layer in range(layers):
            z = EARTH_MM / 2.0 + layer * EARTH_MM
            for row in range(rows):
                y = y0 + margin_y + EARTH_MM / 2.0 + row * EARTH_MM
                for x in xs:
                    yield x, y, z

    def objects(self):
        objects = []
        if self.spawn_earth_blocks:
            for team in ("red", "blue"):
                sdf = wrap_sdf(earth_sdf(self.earth_rgb[team], self.mu_cardboard))
                for index, (x, y, z) in enumerate(self.earth_positions(team)):
                    objects.append(
                        (
                            f"earth_{team}_{index:02d}",
                            sdf,
                            (m(x), m(y), m(z)),
                            (0.0, 0.0, 0.0, 1.0),
                        )
                    )
        sky = wrap_sdf(sky_sdf(self.mu_cardboard))
        for name, x, y, direction in SKY_BLOCKS:
            objects.append(
                (
                    name,
                    sky,
                    (m(x), m(y), m(SKY_MM / 2.0 + self.sky_clearance)),
                    quat_for_red_direction(direction),
                )
            )
        objects.append(
            (
                "mustika",
                wrap_sdf(mustika_sdf(
                    self.mu_mustika,
                    self.mustika_restitution,
                    self.mustika_rolling_friction,
                    self.mustika_angular_damping,
                )),
                (0.0, 4.25, m(MUSTIKA_Z_MM)),
                (0.0, 0.0, 0.0, 1.0),
            )
        )
        return objects

    def spawn_all(self):
        failures = []
        objects = self.objects()
        self.get_logger().info(f"spawning {len(objects)} dynamic objects")
        for name, sdf, position, orientation in objects:
            request = SpawnEntity.Request()
            request.entity_factory.name = name
            request.entity_factory.sdf = sdf
            request.entity_factory.allow_renaming = False
            pose = Pose()
            pose.position.x, pose.position.y, pose.position.z = position
            (
                pose.orientation.x,
                pose.orientation.y,
                pose.orientation.z,
                pose.orientation.w,
            ) = orientation
            request.entity_factory.pose = pose
            future = self.client.call_async(request)
            rclpy.spin_until_future_complete(self, future, timeout_sec=20.0)
            result = future.result()
            if result is None or not result.success:
                failures.append(name)
                self.get_logger().error(f"failed to spawn {name}")
            else:
                self.get_logger().info(f"spawned {name}")
        if failures:
            self.get_logger().error(
                f"{len(failures)} object(s) failed: {', '.join(failures)}"
            )
            return False
        self.get_logger().info("all dynamic objects spawned")
        return True


def main(argv=None):
    rclpy.init(args=argv)
    node = Spawner()
    try:
        node.connect()
        ok = node.spawn_all()
        return 0 if ok else 1
    except Exception as exc:  # noqa: BLE001 - surface launch failures clearly
        node.get_logger().error(str(exc))
        return 1
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    sys.exit(main())
