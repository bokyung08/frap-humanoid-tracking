"""Feed-forward history encoders using the installed RSL ActorCritic/PPO API."""
import torch
from torch import nn
from rsl_rl.modules import ActorCritic

from g1_candidates.ref_history import ACTOR_DIM, CURRENT_DIM, CRITIC_DIM, HISTORY_DIM, HISTORY_STEPS


class HistoryActor(nn.Module):
    def __init__(self, head, encoder_kind):
        super().__init__()
        self.encoder_kind = encoder_kind
        if encoder_kind == "flat_mlp":
            self.encoder = nn.Sequential(nn.Flatten(1), nn.Linear(HISTORY_STEPS * HISTORY_DIM, 24),
                                         nn.ELU(), nn.Linear(24, 64), nn.ELU())
        elif encoder_kind == "tcn":
            self.encoder = nn.Sequential(nn.Conv1d(HISTORY_DIM, 32, 3), nn.ELU(),
                                         nn.Conv1d(32, 32, 3), nn.ELU(), nn.Flatten(1),
                                         nn.Linear(32 * 6, 64), nn.ELU())
        else:
            raise ValueError("Unknown history encoder")
        self.head = head

    def forward(self, observation):
        if observation.ndim != 2 or observation.shape[-1] != ACTOR_DIM:
            raise ValueError("Expected flat REF plus ten cached past samples")
        history = observation[:, CURRENT_DIM:].reshape(-1, HISTORY_STEPS, HISTORY_DIM)
        encoded = self.encoder(history.transpose(1, 2) if self.encoder_kind == "tcn" else history)
        return self.head(torch.cat((observation[:, :CURRENT_DIM], encoded), dim=-1))


class RefHistoryActorCritic(ActorCritic):
    def __init__(self, num_actor_obs, num_critic_obs, num_actions, *, encoder_kind,
                 actor_hidden_dims=(512, 256, 128), critic_hidden_dims=(512, 256, 128),
                 activation="elu", init_noise_std=1., noise_std_type="scalar", **kwargs):
        if torch.is_inference_mode_enabled():
            raise ValueError("Create trainable modules before inference_mode")
        if (num_actor_obs, num_critic_obs, num_actions) != (ACTOR_DIM, CRITIC_DIM, 29):
            raise ValueError("Require G1 actor1247, critic353, action29")
        if kwargs or list(actor_hidden_dims) != [512, 256, 128] or list(critic_hidden_dims) != [512, 256, 128] or activation != "elu":
            raise ValueError("Keep the fixed REF MLP heads and reject ignored policy arguments")
        if encoder_kind not in ("flat_mlp", "tcn"):
            raise ValueError("Unknown history encoder")
        super().__init__(CURRENT_DIM + 64, CRITIC_DIM, 29,
                         actor_hidden_dims=list(actor_hidden_dims), critic_hidden_dims=list(critic_hidden_dims),
                         activation=activation, init_noise_std=init_noise_std, noise_std_type=noise_std_type)
        self.actor = HistoryActor(self.actor, encoder_kind)


def register_policy():
    """Register only in this worker's Python namespace, never edit installed RSL files."""
    import rsl_rl.runners.on_policy_runner as module
    existing = getattr(module, "RefHistoryActorCritic", None)
    if existing is not None and existing is not RefHistoryActorCritic:
        raise ValueError("Policy registration collision")
    module.RefHistoryActorCritic = RefHistoryActorCritic
