# Sources and Release Notes

## External foundations

- [BeyondMimic motion tracking](https://github.com/HybridRobotics/whole_body_tracking): tracking task and training baseline. The upstream repository identifies its code as MIT licensed. Upstream source and robot assets are not vendored here.
- [Isaac Lab](https://github.com/isaac-sim/IsaacLab): simulation and task APIs. Install separately under its applicable terms.
- [RSL-RL](https://github.com/leggedrobotics/rsl_rl): PPO and ActorCritic interface. The policy extension imports this dependency; its source is not copied into this repository.
- [LAFAN1](https://github.com/ubisoft/ubisoft-laforge-animation-dataset) and [retargeted motions](https://huggingface.co/datasets/lvhaidong/LAFAN1_Retargeting_Dataset): motion references used in the private experiments. These datasets are not redistributed here. Their pages identify the data as CC BY-NC-ND 4.0.

The extension modules in g1_candidates are provided for inspection of this project. No blanket license is assigned to external software or datasets. This public portfolio does not grant additional reuse rights to those materials or imply endorsement by their authors. A permissive license for the project-specific source has not yet been selected.

No private research history, personal course documents, model weights, raw motion, reference pose arrays or robot mesh assets are included. Motion videos, GIFs and rendered images were added after the project owner stated that they hold the necessary publication permission and requested this release. This statement does not relicense the underlying dataset or grant downstream users additional rights. Initial code-release hashes are in publication.json; the subsequent media-release hashes and provenance are in media/publication.json.
