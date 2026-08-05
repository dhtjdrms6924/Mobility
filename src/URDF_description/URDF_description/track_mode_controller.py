#!/usr/bin/env python3
"""
궤도(트랙) 모드 통합 컨트롤러.

  f : 서있기(바퀴 모드) <-> 접기(궤도 모드) 토글
      - 접기: 다리를 120도로 접고, 컨트롤러를 궤도용(velocity)으로 전환
      - 서있기: 컨트롤러를 자세고정용(position)으로 전환하고, 다리를 편다

  (궤도 모드에서만 아래 키 동작)
  i : 트랙 전진
  , : 트랙 후진
  j : 좌회전 (좌측 트랙 느리게/역전)
  l : 우회전 (우측 트랙 느리게/역전)
  k : 트랙 정지
  q : 종료

캐리어(다리)는 사용자가 직접 명령하지 않고, /joint_states 에서 각 ring 조인트의
실제 velocity를 읽어 그 반대값을 leg_velocity_controller 로 계속 publish해서
다리 자세를 폐루프로 고정 유지함.
"""

import sys
import termios
import tty
import threading

import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64MultiArray
from sensor_msgs.msg import JointState
from controller_manager_msgs.srv import SwitchController

STAND_POSE = [0.0, 0.0, 0.0, 0.0]
FOLD_POSE = [-2.0944, 2.0944, 2.0944, -2.0944]

# leg_position_controller / leg_velocity_controller / track_position_controller /
# track_velocity_controller 의 joints 순서와 동일해야 함
RING_JOINTS = ['left_front_ring', 'left_rear_ring', 'right_front_ring', 'right_rear_ring']
CARRIER_JOINTS = ['left_front_carrier', 'left_rear_carrier', 'right_front_carrier', 'right_rear_carrier']

TRACK_SPEED = 3.0  # rad/s, 직진 시 링 속도
TURN_SCALE = 0.6   # 회전 시 좌/우 속도 차이 비율

HELP_TEXT = """
궤도 모드 통합 컨트롤러
--------------------------------
 f : 서있기 <-> 접기(궤도 모드) 토글
 (궤도 모드에서만)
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


class TrackModeController(Node):
    def __init__(self):
        super().__init__('track_mode_controller')

        self.leg_pub = self.create_publisher(Float64MultiArray, '/leg_velocity_controller/commands', 10)
        self.leg_pos_pub = self.create_publisher(Float64MultiArray, '/leg_position_controller/commands', 10)
        self.track_pub = self.create_publisher(Float64MultiArray, '/track_velocity_controller/commands', 10)

        self.joint_state_sub = self.create_subscription(
            JointState, '/joint_states', self.joint_state_callback, 10
        )

        self.switch_client = self.create_client(SwitchController, '/controller_manager/switch_controller')

        self.is_track_mode = False
        self.left_speed = 0.0
        self.right_speed = 0.0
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
        self.leg_pub.publish(msg)

    def send_track_speed(self):
        # left_front, left_rear, right_front, right_rear 순서
        data = [self.left_speed, self.left_speed, self.right_speed, self.right_speed]
        msg = Float64MultiArray()
        msg.data = data
        self.track_pub.publish(msg)

    def switch_controllers(self, activate, deactivate):
        if not self.switch_client.wait_for_service(timeout_sec=2.0):
            self.get_logger().error('switch_controller 서비스를 찾을 수 없습니다')
            return False
        req = SwitchController.Request()
        req.activate_controllers = activate
        req.deactivate_controllers = deactivate
        req.strictness = SwitchController.Request.BEST_EFFORT
        future = self.switch_client.call_async(req)
        rclpy.spin_until_future_complete(self, future, timeout_sec=3.0)
        if future.result() is not None and future.result().ok:
            return True
        self.get_logger().error('컨트롤러 전환 실패')
        return False

    def enter_track_mode(self):
        print("-> 다리 접는 중...")
        fold_msg = Float64MultiArray()
        fold_msg.data = FOLD_POSE
        self.leg_pos_pub.publish(fold_msg)
        # 다리가 실제로 접힐 시간을 좀 줌
        rclpy_sleep(self, 2.0)

        ok = self.switch_controllers(
            activate=['leg_velocity_controller', 'track_velocity_controller'],
            deactivate=['leg_position_controller', 'track_position_controller', 'diff_drive_controller'],
        )
        if ok:
            self.is_track_mode = True
            self.left_speed = 0.0
            self.right_speed = 0.0
            print("-> 궤도 모드 진입 완료. i/,/j/l/k 로 주행하세요.")
        else:
            print("-> 궤도 모드 전환 실패. 컨트롤러 상태를 확인하세요.")

    def exit_track_mode(self):
        # 먼저 정지
        self.left_speed = 0.0
        self.right_speed = 0.0
        self.send_track_speed()
        rclpy_sleep(self, 0.3)

        self.is_track_mode = False  # 폐루프 캐리어 명령 중단

        ok = self.switch_controllers(
            activate=['leg_position_controller', 'track_position_controller', 'diff_drive_controller'],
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


def rclpy_sleep(node, seconds):
    """spin하면서 대기 (콜백이 계속 처리되도록)."""
    end_time = node.get_clock().now().nanoseconds + int(seconds * 1e9)
    while node.get_clock().now().nanoseconds < end_time:
        rclpy.spin_once(node, timeout_sec=0.05)


def main():
    settings = termios.tcgetattr(sys.stdin)
    rclpy.init()
    node = TrackModeController()

    print(HELP_TEXT)

    # 별도 스레드에서 spin (control_loop 타이머와 서비스 콜백이 계속 돌도록)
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

            elif node.is_track_mode:
                if key == 'i':
                    node.left_speed = TRACK_SPEED
                    node.right_speed = TRACK_SPEED
                    node.send_track_speed()
                    print("-> 전진")
                elif key == ',':
                    node.left_speed = -TRACK_SPEED
                    node.right_speed = -TRACK_SPEED
                    node.send_track_speed()
                    print("-> 후진")
                elif key == 'j':
                    node.left_speed = -TRACK_SPEED * TURN_SCALE
                    node.right_speed = TRACK_SPEED * TURN_SCALE
                    node.send_track_speed()
                    print("-> 좌회전")
                elif key == 'l':
                    node.left_speed = TRACK_SPEED * TURN_SCALE
                    node.right_speed = -TRACK_SPEED * TURN_SCALE
                    node.send_track_speed()
                    print("-> 우회전")
                elif key == 'k':
                    node.left_speed = 0.0
                    node.right_speed = 0.0
                    node.send_track_speed()
                    print("-> 정지")

            if key == 'q':
                break
            elif key == '\x03':
                break

    except Exception as e:
        print(e)

    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()