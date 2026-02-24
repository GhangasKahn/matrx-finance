from __future__ import annotations


def build_rllib_pbt_config() -> dict[str, object]:
    return {
        "algo": "PPO",
        "env": "LegionFinRLEnv",
        "framework": "torch",
        "num_workers": 4,
        "num_envs_per_worker": 4,
        "train_batch_size": 4096,
        "sgd_minibatch_size": 256,
        "lr": 3e-4,
        "gamma": 0.99,
        "lambda": 0.95,
        "clip_param": 0.2,
        "entropy_coeff": 0.01,
        "evaluation_interval": 1,
        "pbt": {
            "time_attr": "training_iteration",
            "metric": "episode_reward_mean",
            "mode": "max",
            "perturbation_interval": 4,
            "burn_in_period": 8,
            "resample_probability": 0.25,
            "hyperparam_mutations": {
                "lr": [1e-5, 3e-5, 1e-4, 3e-4, 1e-3],
                "clip_param": [0.1, 0.15, 0.2, 0.25, 0.3],
                "entropy_coeff": [0.0, 0.005, 0.01, 0.02, 0.03],
                "train_batch_size": [2048, 4096, 8192],
            },
        },
    }
