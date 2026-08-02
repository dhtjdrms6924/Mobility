#!/usr/bin/env python3
"""
바퀴 모드 + 궤도 모드 통합 주행 컨트롤러.

  f : 바퀴 모드 <-> 궤도 모드 토글
      - 궤도 모드 진입: 다리를 120도로 접고, 컨트롤러를 궤도용(velocity)으로 전환
      - 바퀴 모드 복귀: 컨트롤러를 자세고정용(position)으로 전환하고, 다리를 편다

  (모드 상관없이 항상 동작)
  i : 전진
  , : 후진
  j : 좌회전
  l : 우회전
  k : 정지
  q : 종료

  - 바퀴 모드일 때는 /diff_drive_controller/cmd_vel_unstamped 로 Twist publish
  - 궤도 모드일 때는 ring 회전 명령과 /track_cmd_vel 물리 트랙 명령을 함께 publish
    (좌/우 조인트 축 방향이 URDF 상 서로 반대라, 좌우에 부호를 다르게 넣어야
     실제로는 "같은 방향"이 됨 - diff_drive_controller의
     right_wheel_radius_multiplier=-1.0 과 동일한 이유)

캐리어(다리)는 사용자가 직접 명령하지 않고, /joint_states 에서 각 ring 조인트의
실제 velocity를 읽어 그 반대값을 leg_velocity_controller 로 계속 publish해서
다리 자세를 폐루프로 고정 유지함.
"""

import sys
import termios
import time
import tty
import threading

import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64MultiArray
from geometry_msgs.msg import Twist
from sensor_msgs.msg import JointState
from controller_manager_msgs.srv import SwitchController

STAND_POSE = [0.0, 0.0, 0.0, 0.0]
FOLD_POSE = [-2.0944, 2.0944, 2.0944, -2.0944]

# leg_*/track_* 컨트롤러들의 joints 파라미터 순서와 동일해야 함
RING_JOINTS = ['left_front_ring', 'left_rear_ring', 'right_front_ring', 'right_rear_ring']

# 링 조인트 축 방향 부호: 좌측 +1, 우측 -1 (URDF 축 정의 기준, 바퀴와 동일한 이유)
RING_SIGN = {
    'left_front_ring': 1.0,
    'left_rear_ring': 1.0,
    'right_front_ring': -1.0,
    'right_rear_ring': -1.0,
}

TRACK_SPEED = 3.0   # rad/s, 직진 시 트랙 속도(물리적 기준, 부호 보정 전)
TURN_SCALE = 0.6    # 회전 시 좌/우 속도 차이 비율
TRACK_LINEAR_SPEED = 0.3   # m/s, Gazebo TrackController 차량 선속도
TRACK_ANGULAR_SPEED = 0.6  # rad/s, Gazebo TrackController 차량 각속도

WHEEL_LINEAR_SPEED = 0.5   # m/s
WHEEL_ANGULAR_SPEED = 1.0  # rad/s

HELP_TEXT = """
바퀴/궤도 통합 주행 컨트롤러
--------------------------------
 f : 바퀴 모드 <-> 궤도 모드 토글
 i : 전진   , : 후진
 j : 좌회전  l : 우회전
 k : 정지
 q : 종료
--------------------------------
"""


def get_key(settings):
    tty.setraw(sys.stdin.fileno())
    key = sys.stdin.read(1)
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
    return key


class DriveController(Node):
    def __init__(self):
        super().__init__('drive_controller')

        self.leg_vel_pub = self.create_publisher(Float64MultiArray, '/leg_velocity_controller/commands', 10)
        self.leg_pos_pub = self.create_publisher(Float64MultiArray, '/leg_position_controller/commands', 10)
        self.track_pub = self.create_publisher(Float64MultiArray, '/track_velocity_controller/commands', 10)
        self.track_cmd_vel_pub = self.create_publisher(
            Twist, '/track_cmd_vel', 10
        )
        self.cmd_vel_pub = self.create_publisher(Twist, '/diff_drive_controller/cmd_vel_unstamped', 10)

        self.joint_state_sub = self.create_subscription(
            JointState, '/joint_states', self.joint_state_callback, 10
        )

        self.switch_client = self.create_client(SwitchController, '/controller_manager/switch_controller')

        self.is_track_mode = False
        self.linear = 0.0   # -1.0 ~ 1.0, 방향 성분 (물리적 전진=+1)
        self.angular = 0.0  # -1.0 ~ 1.0, 방향 성분 (물리적 좌회전=+1)
        self.latest_ring_velocity = {j: 0.0 for j in RING_JOINTS}

        # 캐리어 보정용 폐루프 타이머 (궤도 모드일 때만 publish)
        self.timer = self.create_timer(0.02, self.control_loop)  # 50Hz

    def joint_state_callback(self, msg: JointState):
        for name, velocity in zip(msg.name, msg.velocity):
            if name in self.latest_ring_velocity:
                self.latest_ring_velocity[name] = velocity

    def control_loop(self):
        if not self.is_track_mode:
            return
        # 캐리어 velocity = -ring 실측 velocity (같은 코너 축 방향이 서로 동일하므로 부호만 반전)
        msg = Float64MultiArray()
        msg.data = [-self.latest_ring_velocity[j] for j in RING_JOINTS]
        self.leg_vel_pub.publish(msg)

    def send_drive_command(self):
        if self.is_track_mode:
            # 물리적 좌/우 트랙 속도 계산 (전진=+, 좌회전이면 좌측 느림/우측 빠름)
            left_phys = self.linear * TRACK_SPEED - self.angular * TRACK_SPEED * TURN_SCALE
            right_phys = self.linear * TRACK_SPEED + self.angular * TRACK_SPEED * TURN_SCALE

            data = []
            for j in RING_JOINTS:
                phys = left_phys if 'left' in j else right_phys
                data.append(phys * RING_SIGN[j])

            msg = Float64MultiArray()
            msg.data = data
            self.track_pub.publish(msg)

            # Gazebo TrackedVehicle가 실제 지면 추진력을 생성하는 Twist 명령.
            # 위 ring 명령(rad/s)은 기구 동작, 이 명령(m/s, rad/s)은 추진을 담당한다.
            track_twist = Twist()
            track_twist.linear.x = self.linear * TRACK_LINEAR_SPEED
            track_twist.angular.z = self.angular * TRACK_ANGULAR_SPEED
            self.track_cmd_vel_pub.publish(track_twist)
        else:
            twist = Twist()
            twist.linear.x = self.linear * WHEEL_LINEAR_SPEED
            twist.angular.z = self.angular * WHEEL_ANGULAR_SPEED
            self.cmd_vel_pub.publish(twist)

    def switch_controllers(self, activate, deactivate):
        if not self.switch_client.wait_for_service(timeout_sec=2.0):
            self.get_logger().error('switch_controller 서비스를 찾을 수 없습니다')
            return False
        req = SwitchController.Request()
        req.activate_controllers = activate
        req.deactivate_controllers = deactivate
        req.strictness = SwitchController.Request.BEST_EFFORT
        future = self.switch_client.call_async(req)

        # 이 node는 main()의 background executor에서 이미 spin 중이다. 같은 node를
        # 여기서 다시 spin하면 "node already added to executor" 오류가 발생하므로
        # executor는 callback을 처리하게 두고 future 완료만 기다린다.
        deadline = time.monotonic() + 3.0
        while rclpy.ok() and not future.done():
            if time.monotonic() >= deadline:
                self.get_logger().error('컨트롤러 전환 응답 시간 초과')
                return False
            time.sleep(0.01)

        if future.result() is not None and future.result().ok:
            return True
        self.get_logger().error('컨트롤러 전환 실패')
        return False

    def enter_track_mode(self):
        # 먼저 바퀴 정지
        self.linear = 0.0
        self.angular = 0.0
        self.cmd_vel_pub.publish(Twist())

        print("-> 다리 접는 중...")
        fold_msg = Float64MultiArray()
        fold_msg.data = FOLD_POSE
        self.leg_pos_pub.publish(fold_msg)
        time.sleep(2.0)

        ok = self.switch_controllers(
            activate=['leg_velocity_controller', 'track_velocity_controller'],
            deactivate=[
                'diff_drive_controller',
                'leg_position_controller',
                'track_position_controller',
            ],
        )
        if ok:
            self.is_track_mode = True
            print("-> 궤도 모드 진입 완료. i/,/j/l/k 로 주행하세요.")
        else:
            print("-> 궤도 모드 전환 실패. 컨트롤러 상태를 확인하세요.")

    def exit_track_mode(self):
        self.linear = 0.0
        self.angular = 0.0
        self.send_drive_command()
        time.sleep(0.3)

        self.is_track_mode = False

        ok = self.switch_controllers(
            activate=[
                'diff_drive_controller',
                'leg_position_controller',
                'track_position_controller',
            ],
            deactivate=['leg_velocity_controller', 'track_velocity_controller'],
        )
        if ok:
            print("-> 바퀴 모드로 복귀 중, 다리를 펴는 중...")
            stand_msg = Float64MultiArray()
            stand_msg.data = STAND_POSE
            self.leg_pos_pub.publish(stand_msg)
            print("-> 바퀴 모드 복귀 완료.")
        else:
            print("-> 바퀴 모드 전환 실패. 컨트롤러 상태를 확인하세요.")

def main():
    settings = termios.tcgetattr(sys.stdin)
    rclpy.init()
    node = DriveController()

    print(HELP_TEXT)

    spin_thread = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
    spin_thread.start()

    try:
        while rclpy.ok():
            key = get_key(settings)

            if key == 'f':
                if node.is_track_mode:
                    node.exit_track_mode()
                else:
                    node.enter_track_mode()

            elif key == 'i':
                node.linear = 1.0
                node.angular = 0.0
                node.send_drive_command()
                print("-> 전진")
            elif key == ',':
                node.linear = -1.0
                node.angular = 0.0
                node.send_drive_command()
                print("-> 후진")
            elif key == 'j':
                node.linear = 0.0
                node.angular = 1.0
                node.send_drive_command()
                print("-> 좌회전")
            elif key == 'l':
                node.linear = 0.0
                node.angular = -1.0
                node.send_drive_command()
                print("-> 우회전")
            elif key == 'k':
                node.linear = 0.0
                node.angular = 0.0
                node.send_drive_command()
                print("-> 정지")

            elif key == 'q':
                break
            elif key == '\x03':
                break

    except Exception as e:
        print(e)

    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        # 종료 시 Gazebo 표면 속도와 기존 관절 명령을 모두 정지시킨다.
        node.linear = 0.0
        node.angular = 0.0
        node.send_drive_command()
        # spin thread가 node를 사용 중인 상태에서 node를 먼저 파괴하면 프로세스가
        # abort될 수 있다. executor를 먼저 정지시키고 thread 종료 후 node를 정리한다.
        if rclpy.ok():
            rclpy.shutdown()
        spin_thread.join(timeout=2.0)
        node.destroy_node()


if __name__ == '__main__':
    main()
