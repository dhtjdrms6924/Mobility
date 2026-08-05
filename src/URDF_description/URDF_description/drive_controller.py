#!/usr/bin/env python3
"""
바퀴 / 링 / 캐리어 수동 조작 컨트롤러 (자동 시퀀스 없음)

  m : 조작 대상 전환 (바퀴 -> 링 -> 캐리어 -> 바퀴 ...)

  [바퀴 모드] - diff_drive_controller
    i : 전진   , : 후진   j : 좌회전   l : 우회전   k : 정지

  [링 모드] - track_velocity_controller + TrackedVehicle(/model/URDF/cmd_vel)
    i : 전진(궤도)   , : 후진   j : 좌회전   l : 우회전   k : 정지
    (링 모드로 처음 들어갈 때 자동으로 track_position_controller ->
     track_velocity_controller 로 전환하고, 나갈 때 그 순간 각도를 그대로
     유지하도록 track_position_controller 로 복귀시킴 - 안 그러면 0으로
     스냅되면서 튕길 수 있음)

  [캐리어 모드] - front_leg_position_controller / rear_leg_position_controller
    i : 앞다리 더 접기   , : 앞다리 펴기
    j : 뒷다리 더 접기   l : 뒷다리 펴기
    k : (기능 없음, 확인용 각도 출력)
    한 번 누를 때마다 CARRIER_STEP(기본 0.15 rad)만큼 조금씩 움직임 -
    직접 원하는 각도까지 반복해서 눌러서 조절

  q : 종료 (모든 대상 공통)

캐리어는 항상 position 컨트롤러만 사용해서, ring이 돌아가는 중에도 컨트롤러
자체의 PID가 그 자리를 붙잡아줌 (별도 보정 로직 불필요).
"""

import sys
import termios
import tty
import threading

import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64MultiArray
from geometry_msgs.msg import Twist
from sensor_msgs.msg import JointState
from controller_manager_msgs.srv import SwitchController

FRONT_CARRIER_JOINTS = ['left_front_carrier', 'right_front_carrier']
REAR_CARRIER_JOINTS = ['left_rear_carrier', 'right_rear_carrier']
RING_JOINTS = ['left_front_ring', 'left_rear_ring', 'right_front_ring', 'right_rear_ring']

# carrier <-> 같은 코너의 ring 매핑 (폐루프 보정용). carrier와 ring은 같은
# 코너에서 axis 방향이 완전히 동일해서, absolute_angle = ring_angle +
# carrier_local_angle 로 성립함 (ring이 부모라서, ring이 돌면 carrier
# 프레임도 같이 돌아가려고 하는 걸 상쇄해야 함).
CARRIER_TO_RING = {
    'left_front_carrier': 'left_front_ring',
    'right_front_carrier': 'right_front_ring',
    'left_rear_carrier': 'left_rear_ring',
    'right_rear_carrier': 'right_rear_ring',
}

# 링 조인트 축 방향 부호: 좌측 +1, 우측 -1
RING_SIGN = {
    'left_front_ring': 1.0,
    'left_rear_ring': 1.0,
    'right_front_ring': -1.0,
    'right_rear_ring': -1.0,
}

CARRIER_STEP = 0.15   # rad, 캐리어 모드에서 한 번 누를 때 움직이는 양

TRACK_SPEED = 3.0          # rad/s, ring 조인트 속도(시각적 회전용)
TURN_SCALE = 0.6
TRACKED_LINEAR_SPEED = 0.27   # m/s, TrackedVehicle 실제 추진용
TRACKED_ANGULAR_SPEED = 0.8   # rad/s

WHEEL_LINEAR_SPEED = 0.5
WHEEL_ANGULAR_SPEED = 1.0

MODE_WHEEL = 'wheel'
MODE_RING = 'ring'
MODE_CARRIER = 'carrier'
MODES = [MODE_WHEEL, MODE_RING, MODE_CARRIER]

HELP_TEXT = """
바퀴 / 링 / 캐리어 수동 조작 컨트롤러
--------------------------------
 m : 조작 대상 전환 (바퀴 -> 링 -> 캐리어 -> ...)

 [바퀴]   i/,: 전진/후진   j/l: 좌/우회전   k: 정지
 [링]     i/,: 전진/후진   j/l: 좌/우회전   k: 정지
 [캐리어] i/,: 앞다리 접기/펴기   j/l: 뒷다리 접기/펴기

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

        self.front_leg_pos_pub = self.create_publisher(Float64MultiArray, '/front_leg_position_controller/commands', 10)
        self.rear_leg_pos_pub = self.create_publisher(Float64MultiArray, '/rear_leg_position_controller/commands', 10)
        self.track_vel_pub = self.create_publisher(Float64MultiArray, '/track_velocity_controller/commands', 10)
        self.track_pos_pub = self.create_publisher(Float64MultiArray, '/track_position_controller/commands', 10)
        self.cmd_vel_pub = self.create_publisher(Twist, '/diff_drive_controller/cmd_vel_unstamped', 10)
        self.tracked_cmd_vel_pub = self.create_publisher(Twist, '/model/URDF/cmd_vel', 10)

        self.switch_client = self.create_client(SwitchController, '/controller_manager/switch_controller')

        self.mode = MODE_WHEEL
        self.linear = 0.0
        self.angular = 0.0

        self.front_carrier_angle = 0.0   # 0 = 편 자세, + 방향으로 갈수록 접힘
        self.rear_carrier_angle = 0.0

        # [ring-carrier 폐루프 보정용] carrier의 "절대 목표각" - 매번
        # carrier_command = target_abs - ring_현재각도 로 다시 계산해서
        # publish함. ring이 얼마나 돌든 carrier의 절대 자세가 고정되도록.
        self.front_target_abs = {j: 0.0 for j in FRONT_CARRIER_JOINTS}
        self.rear_target_abs = {j: 0.0 for j in REAR_CARRIER_JOINTS}

        self.latest_ring_position = {j: 0.0 for j in RING_JOINTS}
        self.latest_ring_velocity = {j: 0.0 for j in RING_JOINTS}
        self.ring_velocity_mode = False   # track_velocity_controller가 활성 상태인지

        self.joint_state_sub = self.create_subscription(
            JointState, '/joint_states', self.joint_state_callback, 10
        )
        self.timer = self.create_timer(0.02, self.control_loop)  # 50Hz

    # ------------------------------------------------------------------
    def joint_state_callback(self, msg: JointState):
        for name, position in zip(msg.name, msg.position):
            if name in self.latest_ring_position:
                self.latest_ring_position[name] = position
        if msg.velocity:
            for name, velocity in zip(msg.name, msg.velocity):
                if name in self.latest_ring_velocity:
                    self.latest_ring_velocity[name] = velocity

    def control_loop(self):
        # [항상 실행] carrier가 ring 회전에 끌려가지 않도록 절대 목표각 기준
        # 폐루프로 계속 유지 (모드 상관없이 항상)
        front_msg = Float64MultiArray()
        front_msg.data = [
            self.front_target_abs[j] - self.latest_ring_position[CARRIER_TO_RING[j]]
            for j in FRONT_CARRIER_JOINTS
        ]
        self.front_leg_pos_pub.publish(front_msg)

        rear_msg = Float64MultiArray()
        rear_msg.data = [
            self.rear_target_abs[j] - self.latest_ring_position[CARRIER_TO_RING[j]]
            for j in REAR_CARRIER_JOINTS
        ]
        self.rear_leg_pos_pub.publish(rear_msg)

        # 링 모드에서 주행 중일 때만 계속(50Hz) 반복 publish
        # (TrackedVehicle이 cmd_vel을 계속 안 받으면 내부 타임아웃으로 0 리셋되는 것으로 보임)
        if self.mode == MODE_RING and self.ring_velocity_mode:
            left_phys = self.linear * TRACK_SPEED - self.angular * TRACK_SPEED * TURN_SCALE
            right_phys = self.linear * TRACK_SPEED + self.angular * TRACK_SPEED * TURN_SCALE
            data = []
            for j in RING_JOINTS:
                phys = left_phys if 'left' in j else right_phys
                data.append(phys * RING_SIGN[j])
            msg = Float64MultiArray()
            msg.data = data
            self.track_vel_pub.publish(msg)

            tracked_twist = Twist()
            tracked_twist.linear.x = self.linear * TRACKED_LINEAR_SPEED
            tracked_twist.angular.z = self.angular * TRACKED_ANGULAR_SPEED
            self.tracked_cmd_vel_pub.publish(tracked_twist)

    # ------------------------------------------------------------------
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

    # ------------------------------------------------------------------
    def enter_ring_velocity_mode(self):
        if self.ring_velocity_mode:
            return
        ok = self.switch_controllers(
            activate=['track_velocity_controller'],
            deactivate=['track_position_controller'],
        )
        if ok:
            self.ring_velocity_mode = True
        else:
            print("-> 링 velocity 모드 전환 실패")

    def exit_ring_velocity_mode(self):
        if not self.ring_velocity_mode:
            return

        # [중요] 계단에 걸쳐있을 때, 트랙 추진력을 갑자기 뚝 끊으면 그 힘으로
        # 버티고 있던 균형이 무너지면서 튕겨나갈 수 있음. 순간 정지 대신
        # 0.8초에 걸쳐 서서히 감속.
        start_linear, start_angular = self.linear, self.angular
        ramp_steps = 36
        ramp_duration = 1.8
        for i in range(1, ramp_steps + 1):
            t = i / ramp_steps
            cur_linear = start_linear * (1 - t)
            cur_angular = start_angular * (1 - t)

            left_phys = cur_linear * TRACK_SPEED - cur_angular * TRACK_SPEED * TURN_SCALE
            right_phys = cur_linear * TRACK_SPEED + cur_angular * TRACK_SPEED * TURN_SCALE
            data = []
            for j in RING_JOINTS:
                phys = left_phys if 'left' in j else right_phys
                data.append(phys * RING_SIGN[j])
            vel_msg = Float64MultiArray()
            vel_msg.data = data
            self.track_vel_pub.publish(vel_msg)

            tracked_twist = Twist()
            tracked_twist.linear.x = cur_linear * TRACKED_LINEAR_SPEED
            tracked_twist.angular.z = cur_angular * TRACKED_ANGULAR_SPEED
            self.tracked_cmd_vel_pub.publish(tracked_twist)

            rclpy_sleep(self, ramp_duration / ramp_steps)

        self.linear = 0.0
        self.angular = 0.0
        zero = Float64MultiArray()
        zero.data = [0.0] * len(RING_JOINTS)
        self.track_vel_pub.publish(zero)
        self.tracked_cmd_vel_pub.publish(Twist())

        # [중요] 관성/계단 하중 때문에 속도 0 명령을 줘도 바로 안 멈춤. 고정된
        # 시간을 기다리는 대신, ring의 실제 측정 속도가 충분히 작아질 때까지
        # 계속 확인하면서 기다림 (최대 2초까지) - 그래야 부하 상황에서도 안전함.
        settle_threshold = 0.05  # rad/s
        max_wait = 2.0
        waited = 0.0
        step = 0.05
        while waited < max_wait:
            max_speed = max(abs(self.latest_ring_velocity[j]) for j in RING_JOINTS)
            if max_speed < settle_threshold:
                break
            rclpy_sleep(self, step)
            waited += step
        else:
            print("-> [주의] ring이 완전히 안 멈춘 채로 전환합니다 (2초 초과)")

        # 현재 각도를 그대로 유지하도록 position 컨트롤러에 미리 명령
        # (안 그러면 활성화 순간 0으로 스냅되면서 튕길 수 있음)
        hold = Float64MultiArray()
        hold.data = [self.latest_ring_position[j] for j in RING_JOINTS]
        self.track_pos_pub.publish(hold)

        ok = self.switch_controllers(
            activate=['track_position_controller'],
            deactivate=['track_velocity_controller'],
        )
        if ok:
            hold = Float64MultiArray()
            hold.data = [self.latest_ring_position[j] for j in RING_JOINTS]
            self.track_pos_pub.publish(hold)
            self.ring_velocity_mode = False
        else:
            print("-> 링 position 모드 복귀 실패")

    # ------------------------------------------------------------------
    def switch_mode(self):
        idx = MODES.index(self.mode)
        # 나가는 모드 정리
        if self.mode == MODE_WHEEL:
            self.linear = 0.0
            self.angular = 0.0
            self.cmd_vel_pub.publish(Twist())
        elif self.mode == MODE_RING:
            self.exit_ring_velocity_mode()

        self.mode = MODES[(idx + 1) % len(MODES)]

        # 들어가는 모드 준비
        if self.mode == MODE_RING:
            self.enter_ring_velocity_mode()

        print(f"-> 조작 대상: {self.mode}")

    # ------------------------------------------------------------------
    def nudge_front_carrier(self, delta):
        self.front_carrier_angle += delta
        local_targets = [-self.front_carrier_angle, self.front_carrier_angle]
        for j, local in zip(FRONT_CARRIER_JOINTS, local_targets):
            self.front_target_abs[j] = local + self.latest_ring_position[CARRIER_TO_RING[j]]
        print(f"-> 앞다리 각도: {self.front_carrier_angle:.3f} rad")

    def nudge_rear_carrier(self, delta):
        self.rear_carrier_angle += delta
        local_targets = [self.rear_carrier_angle, -self.rear_carrier_angle]
        for j, local in zip(REAR_CARRIER_JOINTS, local_targets):
            self.rear_target_abs[j] = local + self.latest_ring_position[CARRIER_TO_RING[j]]
        print(f"-> 뒷다리 각도: {self.rear_carrier_angle:.3f} rad")

    # ------------------------------------------------------------------
    def handle_drive_key(self, key):
        if self.mode == MODE_WHEEL:
            if key == 'i':
                self.linear, self.angular = 1.0, 0.0
                print("-> [바퀴] 전진")
            elif key == ',':
                self.linear, self.angular = -1.0, 0.0
                print("-> [바퀴] 후진")
            elif key == 'j':
                self.linear, self.angular = 0.0, 1.0
                print("-> [바퀴] 좌회전")
            elif key == 'l':
                self.linear, self.angular = 0.0, -1.0
                print("-> [바퀴] 우회전")
            elif key == 'k':
                self.linear, self.angular = 0.0, 0.0
                print("-> [바퀴] 정지")
            else:
                return
            twist = Twist()
            twist.linear.x = self.linear * WHEEL_LINEAR_SPEED
            twist.angular.z = self.angular * WHEEL_ANGULAR_SPEED
            self.cmd_vel_pub.publish(twist)

        elif self.mode == MODE_RING:
            if key == 'i':
                self.linear, self.angular = 1.0, 0.0
                print("-> [링] 전진")
            elif key == ',':
                self.linear, self.angular = -1.0, 0.0
                print("-> [링] 후진")
            elif key == 'j':
                self.linear, self.angular = 0.0, 1.0
                print("-> [링] 좌회전")
            elif key == 'l':
                self.linear, self.angular = 0.0, -1.0
                print("-> [링] 우회전")
            elif key == 'k':
                self.linear, self.angular = 0.0, 0.0
                print("-> [링] 정지")
            # 실제 publish는 control_loop()의 50Hz 타이머가 계속 처리

        elif self.mode == MODE_CARRIER:
            if key == 'i':
                self.nudge_front_carrier(CARRIER_STEP)
            elif key == ',':
                self.nudge_front_carrier(-CARRIER_STEP)
            elif key == 'j':
                self.nudge_rear_carrier(CARRIER_STEP)
            elif key == 'l':
                self.nudge_rear_carrier(-CARRIER_STEP)
            elif key == 'k':
                print(f"-> 현재 앞다리={self.front_carrier_angle:.3f} rad, "
                      f"뒷다리={self.rear_carrier_angle:.3f} rad")


def rclpy_sleep(node, seconds):
    end_time = node.get_clock().now().nanoseconds + int(seconds * 1e9)
    while node.get_clock().now().nanoseconds < end_time:
        rclpy.spin_once(node, timeout_sec=0.05)


def main():
    settings = termios.tcgetattr(sys.stdin)
    rclpy.init()
    node = DriveController()

    print(HELP_TEXT)
    print(f"-> 조작 대상: {node.mode}")

    spin_thread = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
    spin_thread.start()

    try:
        while rclpy.ok():
            key = get_key(settings)

            if key == 'm':
                node.switch_mode()
            elif key in ('i', ',', 'j', 'l', 'k'):
                node.handle_drive_key(key)
            elif key == 'q':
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
