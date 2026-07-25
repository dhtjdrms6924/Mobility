#!/usr/bin/env python3
"""
키보드로 다리(캐리어) 자세를 토글하는 노드.

  f : 접기(fold, 120도) <-> 서있기(stand, 0도) 토글
  s : 강제로 서있기(stand)
  d : 강제로 접기(fold)
  q : 종료

/leg_position_controller/commands 로 Float64MultiArray publish.
조인트 순서: [left_front_carrier, left_rear_carrier, right_front_carrier, right_rear_carrier]
"""

import sys
import termios
import tty

import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64MultiArray

STAND_POSE = [0.0, 0.0, 0.0, 0.0]
FOLD_POSE = [-2.0944, 2.0944, 2.0944, -2.0944]

HELP_TEXT = """
다리 자세 토글 컨트롤러
------------------------
 f : 서있기 <-> 접기 토글
 s : 서있기(stand) 강제
 d : 접기(fold) 강제
 q : 종료
------------------------
"""


def get_key(settings):
    tty.setraw(sys.stdin.fileno())
    key = sys.stdin.read(1)
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
    return key


class LegPoseTeleop(Node):
    def __init__(self):
        super().__init__('leg_pose_teleop')
        self.publisher = self.create_publisher(
            Float64MultiArray, '/leg_position_controller/commands', 10
        )
        self.is_folded = False

    def send_pose(self, pose):
        msg = Float64MultiArray()
        msg.data = pose
        self.publisher.publish(msg)


def main():
    settings = termios.tcgetattr(sys.stdin)
    rclpy.init()
    node = LegPoseTeleop()

    print(HELP_TEXT)

    try:
        while rclpy.ok():
            key = get_key(settings)

            if key == 'f':
                node.is_folded = not node.is_folded
                pose = FOLD_POSE if node.is_folded else STAND_POSE
                node.send_pose(pose)
                print(f"-> {'FOLD (접기)' if node.is_folded else 'STAND (서있기)'}")

            elif key == 's':
                node.is_folded = False
                node.send_pose(STAND_POSE)
                print("-> STAND (서있기)")

            elif key == 'd':
                node.is_folded = True
                node.send_pose(FOLD_POSE)
                print("-> FOLD (접기)")

            elif key == 'q':
                break

            elif key == '\x03':  # Ctrl+C
                break

    except Exception as e:
        print(e)

    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()