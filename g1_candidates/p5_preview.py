"""P5: append a fixed, clip-local reference preview; leave the P2 task unchanged."""

import math
import torch

ACTOR_DIM, CRITIC_DIM = 218, 344


def design(variant="future"):
    if variant not in ("future", "control"):
        raise ValueError("P5 variant must be future or architecture-matched current-frame control")
    return {"version": 1, "base": "P2_anchor_fixed", "variant": variant,
            "offset_frames": 5 if variant == "future" else 0, "reference_fps": 50.0,
            "offset_seconds": 0.1 if variant == "future" else 0.0,
            "extension": "reference_joint_pos29_then_joint_vel29",
            "boundary": "clamp_to_last_frame_of_same_clip", "actor_dim": ACTOR_DIM,
            "critic_dim": CRITIC_DIM, "reward_change": False}


def reference_preview(env, command_name="motion", frame_offset=5):
    if type(frame_offset) is not int or frame_offset not in (0, 5):
        raise ValueError("Only the frozen 100ms preview or current-frame control is supported")
    cmd = env.command_manager.get_term(command_name)
    motion = cmd.motion
    if (not math.isclose(float(motion.fps), 50.0, rel_tol=0, abs_tol=1e-6)
            or not math.isclose(float(env.step_dt), 0.02, rel_tol=0, abs_tol=1e-9)):
        raise ValueError("P5 requires matching 50Hz reference and 20ms control timing")
    local = torch.minimum(cmd.time_steps + frame_offset, motion.clip_len[cmd.motion_ids] - 1)
    index = motion.clip_start[cmd.motion_ids] + local
    if motion.joint_pos.shape[1:] != (29,) or motion.joint_vel.shape != motion.joint_pos.shape:
        raise ValueError("Expected G1 reference arrays with29 joints")
    return torch.cat((motion.joint_pos[index], motion.joint_vel[index]), dim=-1)


def configure(env_cfg, variant="future", *, term_factory=None):
    cfg = design(variant)
    if term_factory is None:
        from isaaclab.managers import ObservationTermCfg
        term_factory = ObservationTermCfg
    for group in (env_cfg.observations.policy, env_cfg.observations.critic):
        if hasattr(group, "reference_preview"):
            raise ValueError("P5 observations already configured")
    for group in (env_cfg.observations.policy, env_cfg.observations.critic):
        group.reference_preview = term_factory(
            func=reference_preview, params={"command_name": "motion", "frame_offset": cfg["offset_frames"]})
    return cfg


def check_observations(env):
    obs, extras = env.get_observations()
    critic = extras["observations"]["critic"]
    if obs.shape[1:] != (ACTOR_DIM,) or critic.shape[1:] != (CRITIC_DIM,):
        raise ValueError(f"Unexpected P5 observation shapes: {obs.shape}, {critic.shape}")
    if not torch.isfinite(obs).all() or not torch.isfinite(critic).all():
        raise ValueError("Nonfinite P5 initial observations")

