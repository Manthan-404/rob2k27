cmake_minimum_required(VERSION 3.8)
project(robocon_2027_field)

find_package(ament_cmake REQUIRED)

install(DIRECTORY
  config
  launch
  models
  world
  DESTINATION share/${PROJECT_NAME}
)

install(DIRECTORY tools
  DESTINATION share/${PROJECT_NAME}
)

install(PROGRAMS
  scripts/spawn_game_objects.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
