#!/usr/bin/env python3
"""
ring_to_track_bridge
---------------------
Bridges the *physical* ring-gear joint velocity (what ros2_control's
track_velocity_controller actually commands/reads back on
left_front_ring / left_rear_ring / right_front_ring / right_rear_ring)
to the *virtual* conveyor-belt surface velocity that gz-sim's
TrackController system needs on its <velocity_topic>.

Why this is needed:
  ros2_control's track_velocity_controller spins the ring joints
  themselves (visual/mechanical rotation of the ring-gear mesh).
  gz-sim's TrackController does NOT read joint velocities -- it expects
  an explicit linear speed (m/s) of the track *surface* on its own
  gz-transport topic. This node is the missing link between the two:

      omega_ring [rad/s]  --(x RING_RADIUS)-->  v_track [m/s]

  v_track = omega_ring * RING_RADIUS

  (Exactly the same relation as a real sprocket driving a chain: linear
  chain speed = angular speed of the sprocket * sprocket pitch radius.)

Assumptions / things to double check against real hardware:
  * RING_RADIUS = 0.090 m [STILL ASSUMED, NOT RE-VERIFIED]. This was the
    procedurally-generated belt mesh's radius from the old track_belt_side.stl.
    Now that urdf_final ships a real CAD chain mesh (chain_urdf_v2_1 /
    chain_urdf_v2__1__1) and real ring_urdf_v1_* sprocket meshes, pull the
    actual sprocket pitch radius from the CAD model and update this value --
    it was NOT recomputed as part of the urdf_final swap.
  * Front and rear ring joints on the same side are commanded together
    (same speed) by track_velocity_controller, so we just average them
    for a bit of extra robustness in case they ever diverge slightly.
  * [urdf_final 교체] output topics were updated from track_belt_left/right
    (old procedural belt link names) to chain_urdf_v2_1 / chain_urdf_v2__1__1
    (the real CAD chain link names), matching the new URDF.gazebo's
    TrackController <velocity_topic> entries.
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64

RING_RADIUS = 0.090  # [ASSUMED] ring-gear sprocket pitch radius (m) -- match make_track_v2.py R

LEFT_RING_JOINTS = ["left_front_ring", "left_rear_ring"]
RIGHT_RING_JOINTS = ["right_front_ring", "right_rear_ring"]


class RingToTrackBridge(Node):
    def __init__(self):
        super().__init__("ring_to_track_bridge")

        self.declare_parameter("ring_radius", RING_RADIUS)
        self.declare_parameter("joint_states_topic", "/joint_states")
        # NOTE: these default topic NAMES are deliberately identical to the
        # <velocity_topic> set in the URDF's TrackController plugins, so a
        # simple same-name unidirectional ros_ign_bridge/ros_gz_bridge works
        # (see accompanying bridge_tracks.sh) -- no YAML remap config needed.
        # Change "URDF" to your actual spawned model/entity name if different.
        self.declare_parameter("left_out_topic", "/model/URDF/link/chain_urdf_v2_1/track_cmd_vel")
        self.declare_parameter("right_out_topic", "/model/URDF/link/chain_urdf_v2__1__1/track_cmd_vel")

        self.ring_radius = self.get_parameter("ring_radius").value
        js_topic = self.get_parameter("joint_states_topic").value
        left_topic = self.get_parameter("left_out_topic").value
        right_topic = self.get_parameter("right_out_topic").value

        self.pub_left = self.create_publisher(Float64, left_topic, 10)
        self.pub_right = self.create_publisher(Float64, right_topic, 10)
        self.sub = self.create_subscription(JointState, js_topic, self.joint_state_cb, 10)

        self.get_logger().info(
            f"ring_to_track_bridge up: {js_topic} -> {left_topic} / {right_topic} "
            f"(ring_radius={self.ring_radius} m)"
        )

    def joint_state_cb(self, msg: JointState):
        if not msg.velocity:
            return
        name_to_vel = dict(zip(msg.name, msg.velocity))

        left_vals = [name_to_vel[j] for j in LEFT_RING_JOINTS if j in name_to_vel]
        if left_vals:
            omega_left = sum(left_vals) / len(left_vals)
            v_left = omega_left * self.ring_radius
            self.pub_left.publish(Float64(data=v_left))

        right_vals = [name_to_vel[j] for j in RIGHT_RING_JOINTS if j in name_to_vel]
        if right_vals:
            omega_right = sum(right_vals) / len(right_vals)
            v_right = omega_right * self.ring_radius
            self.pub_right.publish(Float64(data=v_right))


def main(args=None):
    rclpy.init(args=args)
    node = RingToTrackBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
