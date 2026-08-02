#!/usr/bin/env python3
import os
import sys
import termios
import time
import tty

from gz.msgs10.twist_pb2 import Twist
from gz.transport13 import Node


commands = {
    "i": (0.3, 0.0, "전진"),
    ",": (-0.3, 0.0, "후진"),
    "j": (0.0, 0.6, "좌회전"),
    "l": (0.0, -0.6, "우회전"),
    "k": (0.0, 0.0, "정지"),
}

node = Node()
publisher = node.advertise("/model/URDF/cmd_vel", Twist)
time.sleep(1.0)
settings = termios.tcgetattr(sys.stdin)

print("트랙 검증 모드 — i: 전진  ,: 후진  j: 좌회전  l: 우회전  k: 정지  q: 종료")
try:
    while True:
        tty.setraw(sys.stdin.fileno())
        key = sys.stdin.read(1)
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        if key == "q":
            key = "k"
            should_quit = True
        else:
            should_quit = False
        if key not in commands:
            continue
        linear_x, angular_z, label = commands[key]
        message = Twist()
        message.linear.x = linear_x
        message.angular.z = angular_z
        for _ in range(10):
            publisher.publish(message)
            time.sleep(0.05)
        print(label)
        if should_quit:
            break
finally:
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
    os._exit(0)
