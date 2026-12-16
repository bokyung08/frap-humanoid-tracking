"""Cached actor feedback history for a separate, fixed-REF PPO experiment."""
from functools import wraps

import torch

CURRENT_DIM, CRITIC_DIM = 227, 353
HISTORY_STEPS, HISTORY_DIM = 10, 102
ACTOR_DIM = CURRENT_DIM + HISTORY_STEPS * HISTORY_DIM
VARIANTS = ("repeat_mlp", "history_mlp", "history_tcn")
POLICY_TERMS = (("command", 58), ("motion_anchor_pos_b", 3),
                ("motion_anchor_ori_b", 6), ("base_lin_vel", 3),
                ("base_ang_vel", 3), ("joint_pos", 29), ("joint_vel", 29),
                ("actions", 29), ("reference_preview", 58), ("anchor_preview", 9))
HISTORY_SLICE = slice(58, 160)


def design(variant):
    if variant not in VARIANTS:
        raise ValueError("Unknown REF-history condition")
    return {"version": 1, "variant": variant, "base": "P6_ref_100ms",
            "actor_dim": ACTOR_DIM, "critic_dim": CRITIC_DIM,
            "current_actor_dim": CURRENT_DIM, "history_steps": HISTORY_STEPS,
            "history_dim": HISTORY_DIM, "history_offsets_steps": list(range(-10, 0)),
            "control_dt": .02, "history_seconds": .2,
            "history_terms": [name for name, _ in POLICY_TERMS[1:8]],
            "critic_history": False, "future_joint_seconds": .1,
            "future_anchor_seconds": .1, "reward_change": False,
            "padding": "repeat_single_new_segment_observation_until_past_exists",
            "noise": "cache_existing_draw_never_resample",
            "encoder": "tcn" if variant == "history_tcn" else "flat_mlp",
            "history_source": "same_current_sample" if variant == "repeat_mlp" else "past_observations",
            "embedding_dim": 64, "head_hidden_dims": [512, 256, 128],
            "flat_encoder_hidden": 24, "tcn_channels": [32, 32], "tcn_kernels": [3, 3]}


class ActorHistory:
    """Ten previous samples, oldest first; no policy-owned recurrent state."""
    def __init__(self, num_envs, device="cpu"):
        if torch.is_inference_mode_enabled():
            raise ValueError("Allocate history buffers before entering inference_mode")
        self.past = torch.zeros(num_envs, HISTORY_STEPS, HISTORY_DIM, device=device)
        self.current = torch.zeros(num_envs, HISTORY_DIM, device=device)
        self.age_steps = torch.zeros(num_envs, dtype=torch.long, device=device)
        self.initialized = False

    def _check(self, observation):
        if observation.shape != (self.past.shape[0], CURRENT_DIM):
            raise ValueError("Require an already computed 227-dimensional REF actor observation")
        if observation.device != self.past.device or observation.dtype != self.past.dtype:
            raise ValueError("History device/dtype differs from actor observation")

    def read(self, observation):
        self._check(observation)
        current = observation[:, HISTORY_SLICE]
        if not self.initialized:
            self.past.copy_(current.unsqueeze(1).expand_as(self.past))
            self.age_steps.zero_()
            self.initialized = True
        else:
            # Before any action in a segment, padding must share the latest current draw.
            self.past.copy_(torch.where(self.age_steps[:, None, None] == 0, current[:, None, :], self.past))
        # A repeated get_observations call may redraw current noise, but is not a new timestep.
        self.current.copy_(current)

    def advance(self, observation, physical_reset):
        self._check(observation)
        if physical_reset.shape != (self.past.shape[0],) or physical_reset.dtype != torch.bool:
            raise ValueError("Require a per-environment physical reset mask")
        if not self.initialized:
            self.read(observation)
            return
        self.past[:, :-1].copy_(self.past[:, 1:].clone())
        self.past[:, -1].copy_(self.current)
        new = observation[:, HISTORY_SLICE]
        self.past.copy_(torch.where(physical_reset[:, None, None], new[:, None, :], self.past))
        self.age_steps.copy_(torch.where(physical_reset, 0, self.age_steps + 1))
        self.current.copy_(new)

    def pack(self, observation, variant):
        design(variant)
        self._check(observation)
        if not self.initialized:
            raise ValueError("Read an observation before packing history")
        history = (observation[:, HISTORY_SLICE].unsqueeze(1).expand_as(self.past)
                   if variant == "repeat_mlp" else self.past)
        # cat owns its memory: later updates must not alter a stored PPO transition.
        return torch.cat((observation, history.flatten(1)), dim=-1)


class RefHistoryEnv:
    """RSL vector-env adapter; calls the original getter/step exactly once."""
    def __init__(self, env, variant, *, verify_layout=True):
        design(variant)
        if torch.is_inference_mode_enabled():
            raise ValueError("Construct the adapter outside inference_mode")
        self.env, self.variant = env, variant
        self.num_obs, self.num_privileged_obs = ACTOR_DIM, CRITIC_DIM
        self.history = ActorHistory(env.num_envs, env.device)
        self._motion = env.unwrapped.command_manager.get_term("motion")
        if getattr(self._motion, "_ref_history_owner", None) is not None:
            raise ValueError("History already attached")
        if verify_layout:
            self.verify_layout()
        self.reset_serial = torch.zeros(env.num_envs, dtype=torch.int64, device=env.device)
        self._original_resample = self._motion._resample_command

        @wraps(self._original_resample)
        def resample(env_ids):
            result = self._original_resample(env_ids)
            self.reset_serial[env_ids] += 1
            return result

        self._resample_wrapper = resample
        self._motion._resample_command = resample
        self._motion._ref_history_owner = self

    def verify_layout(self):
        manager = self.env.unwrapped.observation_manager
        names = list(manager.active_terms["policy"])
        dimensions = list(manager.group_obs_term_dim["policy"])
        actual = [(name, tuple(size)) for name, size in zip(names, dimensions)]
        expected = [(name, (width,)) for name, width in POLICY_TERMS]
        if actual != expected or tuple(manager.group_obs_dim["critic"]) != (CRITIC_DIM,):
            raise ValueError("REF observation order/dimensions differ from the audited history slice")
        if abs(float(self.env.unwrapped.step_dt) - .02) > 1e-10:
            raise ValueError("Require 20ms control steps")

    def __getattr__(self, name):
        return getattr(self.env, name)

    @property
    def episode_length_buf(self):
        return self.env.episode_length_buf

    @episode_length_buf.setter
    def episode_length_buf(self, value):
        self.env.episode_length_buf = value

    def _pack(self, observation, extras):
        critic = extras["observations"]["critic"]
        if critic.shape != (self.num_envs, CRITIC_DIM):
            raise ValueError("Critic must remain the original current REF353, without history")
        packed = self.history.pack(observation, self.variant)
        groups = {**extras["observations"], "policy": packed}
        return packed, {**extras, "observations": groups}

    def get_observations(self):
        observation, extras = self.env.get_observations()
        self.history.read(observation)
        return self._pack(observation, extras)

    def step(self, actions):
        if not self.history.initialized:
            raise ValueError("Get the initial observation before stepping")
        before = self.reset_serial.clone()
        observation, rewards, dones, extras = self.env.step(actions)
        reset = dones.bool() | (self.reset_serial != before)
        self.history.advance(observation, reset)
        packed, extras = self._pack(observation, extras)
        return packed, rewards, dones, extras

    def reset(self):
        observation, extras = self.env.reset()
        self.history.initialized = False
        self.history.read(observation)
        return self._pack(observation, extras)

    def detach(self):
        if self._motion._resample_command is not self._resample_wrapper:
            raise ValueError("Another component replaced the history reset hook")
        self._motion._resample_command = self._original_resample
        del self._motion._ref_history_owner

    def close(self):
        self.detach()
        return self.env.close()
