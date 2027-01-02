# LUNAVIKO GPU Runner

The Colab notebook is a controlled, user-started worker for the LUNAVIKO AI Studio repository.

## Open in Colab

After this branch is available, open:
https://colab.research.google.com/github/lunaviko7-arch/lunaviko-ai-studio/blob/feature/colab-gpu-runner/studio/LUNAVIKO_GPU_Runner.ipynb

Select **Runtime → Change runtime type → GPU** if you want to run `ai_short`. The `tests` and `3d_preview` tasks can run without CUDA.

## Supported tasks

- `tests`: Python unit tests and story validation.
- `3d_preview`: short Blender-based vertical preview.
- `ai_short`: local AI story/art pipeline; requires CUDA and downloads model weights.

Change the `TASK` variable in the notebook cell. Run cells in order.

## Security and control boundaries

- No public tunnel, remote shell, or arbitrary command listener is created.
- No GitHub token or API key is required for these workflows.
- The notebook checks for local Git changes before updating the checkout.
- It only runs the fixed task commands in the notebook.
- It does not publish or upload videos.
- Colab is temporary and user-controlled. ChatGPT cannot directly attach to a live Colab kernel; share logs or generated media for review.
