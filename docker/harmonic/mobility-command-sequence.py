#!/usr/bin/env python3
import os
import re
import subprocess
import sys
import time

from gz.msgs10.twist_pb2 import Twist
from gz.transport13 import Node


TOPIC = "/model/URDF/cmd_vel"


def print_pose(label):
    result = subprocess.run(
        ["gz", "model", "-m", "URDF", "-p"],
        check=True,
        capture_output=True,
        text=True,
    )
    print(f"--- {label} ---", flush=True)
    print(result.stdout, flush=True)
    vectors = re.findall(r"\[\s*(-?[0-9.eE+]+)\s+(-?[0-9.eE+]+)\s+(-?[0-9.eE+]+)\s*\]", result.stdout)
    if len(vectors) < 2:
        raise RuntimeError("모델 pose의 XYZ/RPY를 해석하지 못했습니다")
    return tuple(float(value) for vector in vectors[:2] for value in vector)


def publish_for(publisher, linear_x, angular_z, duration):
    message = Twist()
    message.linear.x = linear_x
    message.angular.z = angular_z
    deadline = time.monotonic() + duration
    while time.monotonic() < deadline:
        publisher.publish(message)
        time.sleep(0.05)


if len(sys.argv) != 4:
    raise SystemExit("usage: command-sequence LABEL LINEAR_X ANGULAR_Z")

label = sys.argv[1]
linear_x = float(sys.argv[2])
angular_z = float(sys.argv[3])

node = Node()
publisher = node.advertise(TOPIC, Twist)
time.sleep(2.0)

initial_pose = print_pose("initial")
publish_for(publisher, linear_x, angular_z, 4.0)
publish_for(publisher, 0.0, 0.0, 1.0)
final_pose = print_pose(label)

delta_x = final_pose[0] - initial_pose[0]
delta_yaw = final_pose[5] - initial_pose[5]
passed = {
    "forward": delta_x > 0.1,
    "backward": delta_x < -0.1,
    "left_turn": delta_yaw > 0.1,
    "right_turn": delta_yaw < -0.1,
}[label]
print(f"delta_x={delta_x:.6f} m, delta_yaw={delta_yaw:.6f} rad", flush=True)
print(f"{'PASS' if passed else 'FAIL'}: {label}", flush=True)
if not passed:
    os._exit(10)
print("Mobility Harmonic 단일 주행 계측을 완료했습니다.", flush=True)
# gz-transport Python publisher의 종료 대기가 길어지는 경우가 있어, 모든 출력과
# 계측이 끝난 뒤 바인딩 소멸자를 기다리지 않고 프로세스를 종료한다.
os._exit(0)
