"""P2-A ablation: keep R2 intact except for the two global anchor reward widths."""

import math


ANCHOR_STDS = {"motion_global_anchor_pos": 0.3, "motion_global_anchor_ori": 0.4}
BODY_TERMS = ("motion_body_pos", "motion_body_ori", "motion_body_lin_vel", "motion_body_ang_vel")


def freeze_anchor_stds(env_cfg):
    """Call after attach_r2_curriculum, before gym.make; no rollout hooks or tensors."""
    expected = {"amt_" + name for name in (*ANCHOR_STDS, *BODY_TERMS)}
    expected |= {"term_curr_" + name for name in ("anchor_pos", "anchor_ori", "ee_body_pos")}
    expected |= {"penalty_curr_" + name for name in ("action_rate_l2", "joint_limit", "undesired_contacts")}
    active = {name for name, term in vars(env_cfg.curriculum).items()
              if term is not None and hasattr(term, "func")}
    if active != expected:
        raise ValueError("P2-A requires the unmodified full R2 curriculum before applying its ablation")
    for name, std in ANCHOR_STDS.items():
        reward = getattr(env_cfg.rewards, name)
        term = getattr(env_cfg.curriculum, "amt_" + name)
        if (not math.isclose(float(reward.params["std"]), std, rel_tol=0, abs_tol=1e-12)
                or term.params.get("term_name") != name
                or term.func.__name__ != "adapt_tracking_std"):
            raise ValueError(f"Unexpected anchor reward/curriculum configuration: {name}")
    for name in ANCHOR_STDS:
        setattr(env_cfg.curriculum, "amt_" + name, None)
