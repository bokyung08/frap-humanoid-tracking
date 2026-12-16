"""P6 adds reference-anchor intent to frozen P5 without changing the task."""
import math

import torch
from g1_candidates.p5_preview import configure as configure_p5

ACTOR_DIM, CRITIC_DIM = 227, 353
VARIANTS = ("cv", "ref")


def design(variant="cv"):
    if variant not in VARIANTS:
        raise ValueError("P6 supports only cv/ref")
    return {"version": 2, "base": "P5_future", "variant": variant,
            "offset_frames": 5, "reference_fps": 50.0, "offset_seconds": 0.1,
            "extension": "reference_anchor_local_delta_pos3_rot6",
            "frame": "current_reference_anchor", "quaternion": "wxyz",
            "rotation6": "first_two_columns_row_major",
            "boundary": "same_clip_clamp_shared_effective_duration",
            "anchor_body": "torso_link", "cv_velocity": "causal_backward_link_pose_20ms",
            "first_frame_velocity": "zero_no_past", "exported_com_velocity_used": False,
            "actor_dim": ACTOR_DIM, "critic_dim": CRITIC_DIM,
            "reward_change": False, "hidden_layers": [512, 256, 128]}


def anchor_features(position, orientation, velocity, angular_velocity,
                    future_position, future_orientation, duration, variant):
    """All kinematics are world-frame reference data; output uses current ref frame."""
    from isaaclab.utils.math import (matrix_from_quat, quat_conjugate, quat_from_angle_axis,
                                   quat_mul, quat_rotate_inverse)
    if variant not in VARIANTS:
        raise ValueError("Unknown anchor preview variant")
    if variant == "ref":
        translation = quat_rotate_inverse(orientation, future_position - position)
        rotation = quat_mul(quat_conjugate(orientation), future_orientation)
    else:
        translation = quat_rotate_inverse(orientation, velocity) * duration.unsqueeze(-1)
        omega = quat_rotate_inverse(orientation, angular_velocity)
        speed = torch.linalg.vector_norm(omega, dim=-1)
        axis = omega / speed.clamp_min(1e-12).unsqueeze(-1)
        rotation = quat_from_angle_axis(speed * duration, axis)
    rot6 = matrix_from_quat(rotation)[..., :2].reshape(*position.shape[:-1], 6)
    return torch.cat((translation, rot6), dim=-1)


def causal_reference_velocity(position, orientation, previous_position, previous_orientation):
    """Link-origin twist from current/past poses only, never exported COM velocity."""
    from isaaclab.utils.math import axis_angle_from_quat, quat_conjugate, quat_mul
    velocity = (position - previous_position) * 50.0
    world_delta = quat_mul(orientation, quat_conjugate(previous_orientation))
    omega = axis_angle_from_quat(world_delta) * 50.0
    identical = (orientation == previous_orientation).all(dim=-1) | (orientation == -previous_orientation).all(dim=-1)
    omega = torch.where(identical.unsqueeze(-1), torch.zeros_like(omega), omega)
    return velocity, omega


def reference_anchor_preview(env, command_name="motion", variant="cv"):
    if variant not in VARIANTS:
        raise ValueError("Unknown P6 variant")
    cmd = env.command_manager.get_term(command_name)
    motion = cmd.motion
    if (not math.isclose(float(motion.fps), 50.0, abs_tol=1e-6)
            or not math.isclose(float(env.step_dt), 0.02, rel_tol=0, abs_tol=1e-9)):
        raise ValueError("P6 requires 50Hz references and 20ms steps")
    local = cmd.time_steps
    end = torch.minimum(local + 5, motion.clip_len[cmd.motion_ids] - 1)
    current = motion.clip_start[cmd.motion_ids] + local
    previous = motion.clip_start[cmd.motion_ids] + (local - 1).clamp_min(0)
    future = motion.clip_start[cmd.motion_ids] + end
    duration = (end - local).to(torch.float32) / 50.0
    anchor = cmd.robot_anchor_body_index
    # Gather frames first. MotionLoader's public properties index the entire motion buffer.
    position, orientation = motion._body_pos_w[current, anchor], motion._body_quat_w[current, anchor]
    velocity, omega = causal_reference_velocity(position, orientation, motion._body_pos_w[previous, anchor],
                                                 motion._body_quat_w[previous, anchor])
    return anchor_features(position, orientation, velocity, omega,
                           motion._body_pos_w[future, anchor], motion._body_quat_w[future, anchor],
                           duration, variant)


def configure(env_cfg, variant="cv", *, term_factory=None):
    cfg = design(variant)
    if any(hasattr(group, "anchor_preview") for group in (env_cfg.observations.policy, env_cfg.observations.critic)):
        raise ValueError("P6 observations already configured")
    if term_factory is None:
        from isaaclab.managers import ObservationTermCfg
        term_factory = ObservationTermCfg
    configure_p5(env_cfg, "future", term_factory=term_factory)
    for group in (env_cfg.observations.policy, env_cfg.observations.critic):
        group.anchor_preview = term_factory(func=reference_anchor_preview,
                                           params={"command_name": "motion", "variant": variant})
    return cfg


def check_observations(env):
    cmd = env.unwrapped.command_manager.get_term("motion")
    if (cmd.cfg.anchor_body_name != "torso_link"
            or int(cmd.body_indexes[cmd.motion_anchor_body_index]) != cmd.robot_anchor_body_index
            or cmd.robot_anchor_body_index != 9):
        raise ValueError("Reference body mapping differs from the CPU-audited G1 torso index9")
    obs, extras = env.get_observations()
    critic = extras["observations"]["critic"]
    if obs.shape[1:] != (ACTOR_DIM,) or critic.shape[1:] != (CRITIC_DIM,):
        raise ValueError("P6 observation dimensions must be227/353")
    if not torch.isfinite(obs).all() or not torch.isfinite(critic).all():
        raise ValueError("Nonfinite P6 initial observations")
